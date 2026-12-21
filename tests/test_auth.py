import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine

# Tests use a disposable database and a dedicated signing key.
os.environ["SECRET_KEY"] = "test-only-signing-key-for-auth-tests"
import database
from main import app
from schemas.user_schema import UserRegister
from scripts.seed_admin import seed_admin

ACCOUNT = {"email": "learner@example.com", "password": "test-passphrase"}


@pytest.fixture
def engine(tmp_path, monkeypatch):
    test_engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(database, "engine", test_engine)
    yield test_engine
    test_engine.dispose()


def bearer(pair):
    return {"Authorization": "Bearer " + pair["access_token"]}


def refresh(client, pair):
    return client.post("/token/refresh", json={"refresh_token": pair["refresh_token"]})


def test_rotation_and_logout_survive_restart(engine):
    with TestClient(app) as client:
        assert client.post("/register", json=ACCOUNT).status_code == 201
        original = client.post("/login", json=ACCOUNT).json()
        other_session = client.post("/auth/login", json=ACCOUNT).json()
        assert client.get("/users/me", headers=bearer(original)).status_code == 200
        with ThreadPoolExecutor(max_workers=2) as workers:
            attempts = list(workers.map(lambda _: refresh(client, original), range(2)))
        assert sorted(r.status_code for r in attempts) == [200, 401]
        rotated = next(r.json() for r in attempts if r.status_code == 200)

    engine.dispose()
    with TestClient(app) as client:
        assert refresh(client, original).status_code == 401
        assert client.post("/logout", headers=bearer(rotated)).status_code == 200

    engine.dispose()
    with TestClient(app) as client:
        for pair in [original, rotated]:
            assert client.get("/users/me", headers=bearer(pair)).status_code == 401
            assert refresh(client, pair).status_code == 401
        assert refresh(client, other_session).status_code == 200


def test_admin_seed_and_permissions(engine):
    with TestClient(app) as client:
        assert client.get("/users/all").status_code == 401
        assert client.post("/auth/register", json=ACCOUNT).status_code == 201
        user = client.post("/auth/login", json=ACCOUNT).json()
        assert client.get("/users/all", headers=bearer(user)).status_code == 403
        admin = UserRegister(email="admin@example.com", password="admin-test-passphrase")
        with Session(engine) as session:
            assert seed_admin(session, admin)
            assert not seed_admin(session, admin)
            with pytest.raises(ValueError):
                seed_admin(session, UserRegister(**ACCOUNT))
        pair = client.post("/login", json=admin.model_dump()).json()
        users = client.get("/users/all", headers=bearer(pair))
        assert users.status_code == 200
        assert {u["role"] for u in users.json()} == {"admin", "user"}
