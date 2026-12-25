from decimal import Decimal
import pytest
from redis import ConnectionError
from sqlalchemy import select
from sqlmodel import Session
from models.catalog import CatalogState, Product
from models.user_models import Permission, Role, User
from services import redis_store


def payload(category, **changes):
    return {"sku": "SKU-1", "slug": "rice", "name": "Rice", "price": "25000.00", "cost_price": "18000.00",
            "category_id": category, "stock": 10, "attributes": {"weight": "1kg"}, **changes}


def test_crud_cache_and_invalidation(client, admin, category, redis_client):
    assert client.get("/products").headers["X-Cache"] == "MISS"
    assert client.get("/products").headers["X-Cache"] == "HIT"
    key = next(redis_client.scan_iter("products:*"))
    assert 29 <= redis_client.ttl(key) <= 30
    created = client.post("/products", json=payload(category), headers=admin)
    assert created.status_code == 201, created.text
    pid = created.json()["id"]
    assert created.json()["price"] == "25000.00"
    response = client.get("/products")
    assert response.headers["X-Cache"] == "MISS"
    assert response.json()["total"] == 1
    assert client.get(f"/products/{pid}").json()["attributes"] == {"weight": "1kg"}
    assert client.get("/products").headers["X-Cache"] == "HIT"
    changed = client.patch(f"/products/{pid}", json={"stock": 12, "price": "24000.01"}, headers=admin)
    assert changed.status_code == 200, changed.text
    response = client.get("/products")
    assert response.headers["X-Cache"] == "MISS"
    assert response.json()["items"][0]["stock"] == 12
    assert response.json()["items"][0]["price"] == "24000.01"
    assert client.delete(f"/products/{pid}", headers=admin).status_code == 204
    assert client.get("/products").json()["total"] == 0
    assert client.get(f"/products/{pid}").status_code == 404
    assert client.delete(f"/products/{pid}", headers=admin).status_code == 404


@pytest.mark.parametrize("changes", [{"price": "-1"}, {"cost_price": "-1"}, {"price": "1.001"},
    {"price": "10000000000.00"}, {"stock": -1}, {"status": "deleted"}, {"slug": "Bad Slug"},
    {"name": " "}, {"category_id": 999999}, {"image_url": "javascript:alert(1)"}])
def test_product_validation(client, admin, category, changes):
    assert client.post("/products", json=payload(category, **changes), headers=admin).status_code == 422


def test_duplicates_rollback_and_invalid_updates(client, admin, category, engine):
    pid = client.post("/products", json=payload(category), headers=admin).json()["id"]
    client.get("/products")
    with Session(engine) as db:
        version = db.get(CatalogState, 1).version
    assert client.post("/products", json=payload(category, slug="rice-2"), headers=admin).status_code == 409
    assert client.post("/products", json=payload(category, sku="SKU-2"), headers=admin).status_code == 409
    assert client.get("/products").headers["X-Cache"] == "HIT"
    with Session(engine) as db:
        assert db.get(CatalogState, 1).version == version
    for data in ({"price": None}, {"stock": None}, {}, {"stock": -1}):
        assert client.patch(f"/products/{pid}", json=data, headers=admin).status_code == 422
    assert client.patch(f"/products/{pid}", json={"description": None, "image_url": None}, headers=admin).status_code == 200


def test_filters_pagination_and_cache_keys(client, admin, category):
    for i in range(3):
        assert client.post("/products", json=payload(category, sku=f"SKU-{i}", slug=f"item-{i}",
            name=f"Item {i}", status="active" if i < 2 else "inactive"), headers=admin).status_code == 201
    for params, total in [({"page": 1, "size": 1}, 3), ({"page": 2, "size": 1}, 3),
                           ({"category_id": category, "status": "active"}, 2), ({"search": "Item 2"}, 1),
                           ({"search": "%"}, 0)]:
        response = client.get("/products", params=params)
        assert response.headers["X-Cache"] == "MISS"
        assert response.json()["total"] == total
        assert client.get("/products", params=params).headers["X-Cache"] == "HIT"
    assert client.get("/products", params={"size": 101}).status_code == 422
    assert client.get("/products", params={"page": 0}).status_code == 422
    assert client.get("/products", params={"status": "bad"}).status_code == 422


class BrokenRedis:
    def __getattr__(self, name):
        def fail(*args, **kwargs):
            raise ConnectionError("test outage")
        return fail


def test_redis_outage_fallback_and_auth_fail_closed(client, admin, category, monkeypatch):
    client.post("/products", json=payload(category), headers=admin)
    original_redis = redis_store.client
    monkeypatch.setattr(redis_store, "client", BrokenRedis())
    response = client.get("/products")
    assert response.status_code == 200
    assert response.headers["X-Cache"] == "FALLBACK"
    assert response.json()["total"] == 1
    assert client.get("/users/me", headers=admin).status_code == 503
    assert client.post("/products", json=payload(category, sku="new", slug="new"), headers=admin).status_code == 503
    assert client.post("/login", json={"email": "admin@example.com", "password": "admin-test-passphrase"}).status_code == 503
    # Logout can revoke in SQL even while Redis is down.
    assert client.post("/logout", headers=admin).status_code == 200
    monkeypatch.setattr(redis_store, "client", original_redis)
    assert client.get("/users/me", headers=admin).status_code == 401


def test_rbac_is_permission_based(client, admin, category, engine):
    account = {"email": "editor@example.com", "password": "long-password"}
    assert client.post("/register", json={**account, "role": "admin"}).status_code == 422
    assert client.post("/register", json=account).status_code == 201
    tokens = client.post("/login", json=account).json()
    headers = {"Authorization": "Bearer " + tokens["access_token"]}
    assert client.post("/products", json=payload(category), headers=headers).status_code == 403
    assert client.post("/products", json=payload(category)).status_code == 401
    with Session(engine) as db:
        permission = db.exec(select(Permission).where(Permission.code == "products.create")).scalar_one()
        editor = Role(name="editor", permissions=[permission])
        user = db.exec(select(User).where(User.email == account["email"])).scalar_one()
        user.roles.append(editor)
        db.add(user)
        db.commit()
    assert client.post("/products", json=payload(category), headers=headers).status_code == 201
    assert client.patch("/products/1", json={"stock": 20}, headers=headers).status_code == 403
    assert client.delete("/products/1", headers=headers).status_code == 403


def test_category_parent_and_duplicate(client, admin, category):
    data = {"name": "Child", "slug": "child", "parent_id": category}
    assert client.post("/categories", json=data, headers=admin).status_code == 201
    assert client.post("/categories", json=data, headers=admin).status_code == 409
    assert client.post("/categories", json={**data, "slug": "other", "parent_id": 9999}, headers=admin).status_code == 422
    assert len(client.get("/categories").json()) == 2


def test_stale_refill_cannot_poison_new_namespace(client, admin, category, monkeypatch):
    from services import catalog
    pid = client.post("/products", json=payload(category), headers=admin).json()["id"]
    original = catalog.query_products
    injected = False
    def racing_read(db, **kwargs):
        nonlocal injected
        result, elapsed = original(db, **kwargs)
        if not injected:
            injected = True
            # End the source read snapshot, then commit a writer before the old
            # result gets cached. This reproduces the dangerous refill ordering.
            db.rollback()
            response = client.patch(f"/products/{pid}", json={"stock": 999}, headers=admin)
            assert response.status_code == 200
        return result, elapsed
    monkeypatch.setattr(catalog, "query_products", racing_read)
    assert client.get("/products").json()["items"][0]["stock"] == 10
    response = client.get("/products")
    assert response.headers["X-Cache"] == "MISS"
    assert response.json()["items"][0]["stock"] == 999


def test_cache_ttl_expiration(client, redis_client):
    import time
    assert client.get("/products").headers["X-Cache"] == "MISS"
    key = next(redis_client.scan_iter("products:*"))
    assert 29 <= redis_client.ttl(key) <= 30
    # Exercise expiry with a shortened test deadline; production SET TTL remains 30.
    redis_client.client.pexpire(redis_client.prefix + key, 1)
    time.sleep(.02)
    assert client.get("/products").headers["X-Cache"] == "MISS"
