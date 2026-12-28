import os
from uuid import uuid4
os.environ["SECRET_KEY"] = "test-only-signing-key-for-auth-tests"

import fakeredis
import mongomock
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pymongo import MongoClient
from redis import Redis
from sqlmodel import Session
import database
from main import app
from schemas.user_schema import UserRegister
from scripts.seed_admin import seed_admin
from services import redis_store, sync
from services.rbac import seed_roles


class NamespacedRedis:
    def __init__(self, client):
        self.client = client
        self.prefix = "week3test:" + uuid4().hex + ":"
    def ping(self):
        return self.client.ping()
    def get(self, key):
        return self.client.get(self.prefix + key)
    def set(self, key, value, **kwargs):
        return self.client.set(self.prefix + key, value, **kwargs)
    def delete(self, *keys):
        return self.client.delete(*(self.prefix + key for key in keys))
    def ttl(self, key):
        return self.client.ttl(self.prefix + key)
    def scan_iter(self, match="*", **kwargs):
        for key in self.client.scan_iter(match=self.prefix + match, **kwargs):
            yield key[len(self.prefix):]


def migrate(engine, target="head", downgrade=False):
    cfg = Config("alembic.ini")
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        (command.downgrade if downgrade else command.upgrade)(cfg, target)


@pytest.fixture
def redis_client(monkeypatch):
    url = os.getenv("TEST_REDIS_URL")
    raw = Redis.from_url(url, decode_responses=True) if url else fakeredis.FakeRedis(decode_responses=True)
    client = NamespacedRedis(raw)
    monkeypatch.setattr(redis_store, "client", client)
    yield client
    keys = list(client.scan_iter())
    if keys:
        client.delete(*keys)
    raw.close()


@pytest.fixture
def mongo(monkeypatch):
    url = os.getenv("TEST_MONGO_URL")
    client = MongoClient(url, serverSelectionTimeoutMS=3000) if url else mongomock.MongoClient()
    name = "week3test_" + uuid4().hex
    db = client[name]
    monkeypatch.setattr(sync, "mongo_db", db)
    yield db
    client.drop_database(name)
    client.close()


@pytest.fixture
def engine(tmp_path, monkeypatch, redis_client):
    url = os.getenv("TEST_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    test_engine = database.make_engine(url)
    monkeypatch.setattr(database, "engine", test_engine)
    migrate(test_engine)
    with Session(test_engine) as session:
        seed_roles(session)
        session.commit()
    yield test_engine
    migrate(test_engine, "base", downgrade=True)
    test_engine.dispose()


@pytest.fixture
def client(engine):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin(client, engine):
    account = UserRegister(email="admin@example.com", password="admin-test-passphrase")
    with Session(engine) as db:
        seed_admin(db, account)
    tokens = client.post("/login", json=account.model_dump()).json()
    return {"Authorization": "Bearer " + tokens["access_token"]}


@pytest.fixture
def category(client, admin):
    response = client.post("/categories", json={"name": "Groceries", "slug": "groceries"}, headers=admin)
    assert response.status_code == 201, response.text
    return response.json()["id"]
