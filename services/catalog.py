import hashlib
import json
import logging
import os
from time import perf_counter
from redis import RedisError
from sqlalchemy import func, update
from sqlmodel import select
from config import CACHE_TTL
from models.catalog import CatalogState, Product
from schemas.catalog import ProductPage, ProductPublic
from services import redis_store

logger = logging.getLogger("catalog")
CACHE_ENABLED = os.getenv("PRODUCT_CACHE_ENABLED", "true").lower() == "true"


def product_filters(category_id=None, search=None, status=None):
    filters = []
    if category_id is not None:
        filters.append(Product.category_id == category_id)
    if status is not None:
        filters.append(Product.status == status)
    if search:
        # Treat LIKE metacharacters as literal text supplied by the user.
        escaped = search.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        filters.append(Product.name.like(f"%{escaped}%", escape="!"))
    return filters


def query_products(db, page=1, size=20, category_id=None, search=None, status=None):
    started = perf_counter()
    filters = product_filters(category_id, search, status)
    total = db.exec(select(func.count()).select_from(Product).where(*filters)).one()
    # Explicit response projection: avoid loading ORM relationships (no N+1).
    columns = [getattr(Product, name) for name in ProductPublic.model_fields]
    rows = db.execute(select(*columns).where(*filters).order_by(Product.id).offset((page - 1) * size).limit(size)).mappings()
    result = ProductPage(items=[ProductPublic.model_validate(dict(row)) for row in rows], total=total, page=page, size=size)
    elapsed = (perf_counter() - started) * 1000
    logger.info("products SQL query_ms=%.3f rows=%s", elapsed, len(result.items))
    return result, elapsed


def list_products(db, page=1, size=20, category_id=None, search=None, status=None):
    args = dict(page=page, size=size, category_id=category_id, search=search, status=status)
    if not CACHE_ENABLED:
        result, elapsed = query_products(db, **args)
        return result, "BYPASS", elapsed
    # SQL version is incremented in the product transaction. Redis failure during
    # invalidation cannot make an obsolete response visible in the new namespace.
    version = db.exec(select(CatalogState.version).where(CatalogState.id == 1)).one()
    digest = hashlib.sha256(json.dumps(args, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    key = f"products:v{version}:{digest}"
    cache_status = "MISS"
    try:
        cached = redis_store.client.get(key)
        if cached:
            result = ProductPage.model_validate_json(cached)
            logger.info("Cache HIT key=%s", key)
            return result, "HIT", 0.0
    except (RedisError, ValueError):
        logger.warning("Product cache unavailable or invalid; using SQL")
        cache_status = "FALLBACK"
    logger.info("Cache MISS key=%s", key)
    result, elapsed = query_products(db, **args)
    try:
        redis_store.client.set(key, result.model_dump_json(), ex=CACHE_TTL)
    except RedisError:
        cache_status = "FALLBACK"
    return result, cache_status, elapsed


def bump_catalog_version(db):
    old = db.exec(select(CatalogState.version).where(CatalogState.id == 1).with_for_update()).one()
    db.execute(update(CatalogState).where(CatalogState.id == 1).values(version=CatalogState.version + 1))
    return old


def invalidate_products(old_version):
    """Called only after SQL COMMIT. Old namespaces also expire within 30s."""
    try:
        for key in redis_store.client.scan_iter(match=f"products:v{old_version}:*", count=100):
            redis_store.client.delete(key)
        logger.info("Invalidated products namespace v%s after commit", old_version)
    except RedisError:
        logger.warning("Redis invalidation failed; SQL namespace already changed")
