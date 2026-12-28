from concurrent.futures import ThreadPoolExecutor
from threading import Event
import pytest
from pymongo.errors import AutoReconnect
from sqlmodel import Session
from models.catalog import Product
from services.sync import SyncBusy, run_sync, sync_lock
from tests.test_products import payload


def test_full_sync_upsert_update_delete_and_empty(client, admin, category, engine, mongo):
    pid = client.post("/products", json=payload(category), headers=admin).json()["id"]
    result = run_sync(engine, mongo, retry_delay=0)
    assert result["status"] == "success"
    assert result["total_records"] == result["synced_records"] == 1
    assert mongo.products.find_one({"_id": pid})["price"] == "25000.00"
    assert run_sync(engine, mongo)["synced_records"] == 1
    assert mongo.products.count_documents({}) == 1
    client.patch(f"/products/{pid}", json={"name": "Updated"}, headers=admin)
    assert run_sync(engine, mongo)["status"] == "success"
    assert mongo.products.find_one({"_id": pid})["name"] == "Updated"
    client.delete(f"/products/{pid}", headers=admin)
    result = run_sync(engine, mongo)
    assert result["total_records"] == result["synced_records"] == 0
    assert mongo.products.count_documents({}) == 0
    assert mongo.sync_logs.count_documents({"status": "success"}) == 4
    log = mongo.sync_logs.find_one({"job_id": result["job_id"]})
    assert log["finished_at"] is not None and log["duration_ms"] >= 0
    assert mongo.sync_state.find_one({"_id": "products"})["job_id"] == result["job_id"]


def test_failed_sync_retains_old_copy_watermark_and_retries(client, admin, category, engine, mongo, monkeypatch):
    client.post("/products", json=payload(category), headers=admin)
    old = run_sync(engine, mongo)
    mongo.products.insert_one({"_id": 999999, "name": "old backup", "_sync_job": "old"})
    original = type(mongo.products).replace_one
    def fail(self, *args, **kwargs):
        raise AutoReconnect("injected")
    monkeypatch.setattr(type(mongo.products), "replace_one", fail)
    with pytest.raises(AutoReconnect):
        run_sync(engine, mongo, attempts=3, retry_delay=0)
    assert mongo.sync_state.find_one({"_id": "products"})["job_id"] == old["job_id"]
    assert mongo.products.find_one({"_id": 999999}) is not None
    assert mongo.sync_logs.count_documents({"status": "failed"}) == 3
    monkeypatch.setattr(type(mongo.products), "replace_one", original)
    assert run_sync(engine, mongo)["status"] == "success"
    assert mongo.products.find_one({"_id": 999999}) is None


def test_overlapping_sync_rejected(engine, mongo):
    with sync_lock(engine):
        with pytest.raises(SyncBusy):
            run_sync(engine, mongo)
    assert mongo.sync_logs.count_documents({}) == 0


def test_manual_sync_permissions_and_scheduler(client, admin, mongo):
    assert client.post("/admin/sync").status_code == 401
    result = client.post("/admin/sync", headers=admin)
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "success"
    from scripts.worker import build_scheduler
    scheduler = build_scheduler()
    job = scheduler.get_job("daily_products")
    assert job.max_instances == 1
    assert str(job.trigger.timezone) == "Asia/Ho_Chi_Minh"
    assert "hour='2'" in str(job.trigger)


def test_scheduler_executes_job_without_request(engine, mongo):
    from apscheduler.schedulers.background import BackgroundScheduler
    from scripts.worker import scheduled_sync
    done = Event()
    def invoke():
        try:
            scheduled_sync()
        finally:
            done.set()
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(invoke, "date")
    scheduler.start()
    try:
        assert done.wait(10), "Scheduler did not execute the job"
        assert mongo.sync_logs.count_documents({"status": "success"}) == 1
    finally:
        scheduler.shutdown()


def test_lost_lock_connection_aborts_instead_of_retrying_unlocked(engine, mongo, monkeypatch):
    from sqlalchemy.exc import DBAPIError
    from services import sync
    calls = []
    original = sync._attempt
    def lose_connection(*args):
        calls.append(1)
        raise DBAPIError("SELECT", {}, RuntimeError("connection lost"), connection_invalidated=True)
    monkeypatch.setattr(sync, "_attempt", lose_connection)
    with pytest.raises(DBAPIError):
        run_sync(engine, mongo, attempts=3, retry_delay=0)
    assert len(calls) == 1
    assert mongo.sync_state.find_one({"_id": "products"}) is None
    monkeypatch.setattr(sync, "_attempt", original)
    assert run_sync(engine, mongo)["status"] == "success"
