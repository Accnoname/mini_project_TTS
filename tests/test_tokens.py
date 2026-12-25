from datetime import datetime, timedelta, timezone
import jwt
from sqlmodel import Session, select
from models.auth_session import AuthSession, RefreshToken
from models.user_models import User
from utils.jwt_handler import SECRET_KEY

ACCOUNT = {"email": "learner@example.com", "password": "test-passphrase"}


def test_expiry_wrong_type_audit_and_disabled_user(client, engine, redis_client):
    client.post("/register", json=ACCOUNT)
    pair = client.post("/login", json=ACCOUNT).json()
    header = {"Authorization": "Bearer " + pair["access_token"]}
    with Session(engine) as db:
        audit = db.exec(select(RefreshToken)).one()
        assert audit.user_agent and audit.ip_address
        assert not audit.revoked
        assert audit.jti != pair["refresh_token"]
    claims = jwt.decode(pair["access_token"], SECRET_KEY, algorithms=["HS256"])
    assert 604790 <= redis_client.ttl(f"auth:session:{claims['sid']}") <= 604800
    claims["exp"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    expired = jwt.encode(claims, SECRET_KEY, algorithm="HS256")
    assert client.get("/users/me", headers={"Authorization": "Bearer " + expired}).status_code == 401
    refresh_claims = jwt.decode(pair["refresh_token"], SECRET_KEY, algorithms=["HS256"])
    refresh_claims["exp"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert client.post("/token/refresh", json={"refresh_token": jwt.encode(refresh_claims, SECRET_KEY, algorithm="HS256")}).status_code == 401
    assert client.post("/token/refresh", json={"refresh_token": pair["access_token"]}).status_code == 401
    assert client.get("/users/me", headers={"Authorization": "Bearer " + pair["refresh_token"]}).status_code == 401
    assert client.get("/users/me", headers={"Authorization": "Bearer " + pair["access_token"] + "tampered"}).status_code == 401
    with Session(engine) as db:
        user = db.exec(select(User)).one()
        user.is_active = False
        db.add(user)
        db.commit()
    assert client.get("/users/me", headers=header).status_code == 401
    assert client.post("/token/refresh", json={"refresh_token": pair["refresh_token"]}).status_code == 401
    assert client.post("/login", json=ACCOUNT).status_code == 401


def test_sql_revocation_overrides_stale_redis(client, redis_client, engine):
    client.post("/register", json=ACCOUNT)
    pair = client.post("/login", json=ACCOUNT).json()
    claims = jwt.decode(pair["access_token"], SECRET_KEY, algorithms=["HS256"])
    headers = {"Authorization": "Bearer " + pair["access_token"]}
    assert client.post("/logout", headers=headers).status_code == 200
    redis_client.set(f"auth:session:{claims['sid']}", claims["sub"], ex=3600)
    assert client.get("/users/me", headers=headers).status_code == 401
    assert client.post("/token/refresh", json={"refresh_token": pair["refresh_token"]}).status_code == 401
    with Session(engine) as db:
        assert db.exec(select(RefreshToken)).one().revoked
        assert db.exec(select(AuthSession)).first() is None


def test_expired_sql_session_denied_even_with_valid_jwt(client, engine):
    from models.user_models import utcnow
    client.post("/register", json=ACCOUNT)
    pair = client.post("/login", json=ACCOUNT).json()
    with Session(engine) as db:
        active = db.exec(select(AuthSession)).one()
        active.expired_at = utcnow() - timedelta(seconds=1)
        db.add(active)
        db.commit()
    assert client.get("/users/me", headers={"Authorization": "Bearer " + pair["access_token"]}).status_code == 401
    assert client.post("/token/refresh", json={"refresh_token": pair["refresh_token"]}).status_code == 401
