import logging
import time
from contextlib import contextmanager
from threading import Lock
from uuid import uuid4
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from sqlalchemy import func, text
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select
import database
from config import MONGO_DATABASE, MONGO_URL
from models.catalog import Product
from models.user_models import utcnow
from schemas.catalog import ProductPublic

logger = logging.getLogger("sync")
mongo_client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=3000, connectTimeoutMS=3000, socketTimeoutMS=10000)
mongo_db = mongo_client[MONGO_DATABASE]
_local_lock = Lock()


class SyncBusy(Exception):
    pass


@contextmanager
def sync_lock(engine):
    if engine.dialect.name == "mysql":
        # Connection-scoped lock has no expiring lease: long jobs cannot overlap.
        with engine.connect() as connection:
            acquired = connection.execute(text("SELECT GET_LOCK('week3_products_sync', 0)")).scalar()
            connection.commit()
            if acquired != 1:
                raise SyncBusy("Another sync is running")
            try:
                yield connection
            finally:
                try:
                    if not connection.invalidated:
                        connection.execute(text("SELECT RELEASE_LOCK('week3_products_sync')"))
                        connection.commit()
                except SQLAlchemyError:
                    logger.error("Sync lock connection lost during cleanup")
    else:
        # SQLite is only for local tests, which run in one process.
        if not _local_lock.acquire(blocking=False):
            raise SyncBusy("Another sync is running")
        try:
            yield engine
        finally:
            _local_lock.release()


def _attempt(engine, mongo):
    started, timer, job_id = utcnow(), time.perf_counter(), str(uuid4())
    log = dict(job_id=job_id, started_at=started, finished_at=None, status="running",
               total_records=0, synced_records=0, failed_records=0, duration_ms=0, error_message=None)
    mongo.sync_logs.insert_one(dict(log))
    try:
        with Session(engine) as db:
            # MySQL REPEATABLE READ gives one source snapshot for count + pages.
            log["total_records"] = db.exec(select(func.count()).select_from(Product)).one()
            last_id = 0
            while True:
                rows = db.exec(select(Product).where(Product.id > last_id).order_by(Product.id).limit(200)).all()
                if not rows:
                    break
                for product in rows:
                    # JSON-mode encodes money as exact decimal strings, never floats.
                    document = ProductPublic.model_validate(product).model_dump(mode="json")
                    document.update(_id=product.id, _sync_job=job_id, synced_at=utcnow())
                    mongo.products.replace_one({"_id": product.id}, document, upsert=True)
                    log["synced_records"] += 1
                last_id = rows[-1].id
                db.expunge_all()
        # Sweep only after the complete snapshot was copied. Empty SQL deletes all
        # replica products as well. Failed partial copies must never trigger sweep.
        mongo.products.delete_many({"_sync_job": {"$ne": job_id}})
        log.update(status="success", finished_at=utcnow(), duration_ms=round((time.perf_counter() - timer) * 1000))
        mongo.sync_logs.update_one({"job_id": job_id}, {"$set": log})
        # Success watermark is published after copy, deletion and success logging.
        mongo.sync_state.update_one({"_id": "products"}, {"$set": {"job_id": job_id, "last_success_at": log["finished_at"]}}, upsert=True)
        logger.info("Sync success job_id=%s records=%s duration_ms=%s", job_id, log["synced_records"], log["duration_ms"])
        return log
    except Exception as error:
        log.update(status="failed", finished_at=utcnow(), failed_records=max(0, log["total_records"] - log["synced_records"]),
                   duration_ms=round((time.perf_counter() - timer) * 1000), error_message=type(error).__name__)
        try:
            mongo.sync_logs.update_one({"job_id": job_id}, {"$set": log})
        except PyMongoError:
            logger.error("Cannot persist sync failure log job_id=%s", job_id)
        logger.error("Sync failed job_id=%s error_type=%s", job_id, type(error).__name__)
        raise


def run_sync(engine=None, mongo=None, attempts=3, retry_delay=1):
    engine = engine if engine is not None else database.engine
    mongo = mongo if mongo is not None else mongo_db
    with sync_lock(engine) as source:
        mongo.sync_logs.create_index("job_id", unique=True)
        for attempt in range(attempts):
            try:
                return _attempt(source, mongo)
            except (PyMongoError, SQLAlchemyError) as error:
                # A reconnect would lose the connection-scoped advisory lock.
                # Abort this invocation; a new invocation must acquire it again.
                if getattr(error, "connection_invalidated", False) or getattr(source, "invalidated", False):
                    raise
                if attempt + 1 == attempts:
                    raise
                time.sleep(retry_delay * (2 ** attempt))
