import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import jwt
from jwt import InvalidTokenError
from sqlalchemy import delete, update
from sqlmodel import Session
from models.auth_session import AuthSession, RefreshToken
from models.user_models import User, utcnow
from schemas.token_schema import Token
from services import redis_store

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY or len(SECRET_KEY) < 32 or SECRET_KEY.startswith("replace-"):
    raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters in .env")
ALGORITHM = "HS256"


def _token_pair(user_id: int, sid: str, refresh_jti: str) -> Token:
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "sid": sid, "iat": now}
    def encode(kind, jti, lifetime):
        return jwt.encode({**claims, "type": kind, "jti": jti, "exp": now + lifetime}, SECRET_KEY, algorithm=ALGORITHM)
    return Token(access_token=encode("access", str(uuid4()), timedelta(minutes=30)),
                 refresh_token=encode("refresh", refresh_jti, timedelta(days=7)))


def _decode(token: str, kind: str) -> dict | None:
    try:
        claims = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM],
                            options={"require": ["exp", "iat", "sub", "sid", "jti", "type"]})
    except InvalidTokenError:
        return None
    if claims["type"] != kind or not isinstance(claims["sub"], str):
        return None
    if not claims["sub"].isascii() or not claims["sub"].isdecimal():
        return None
    if not all(isinstance(claims[k], str) and claims[k] for k in ("sid", "jti")):
        return None
    return claims


def _cache_session(sid, user_id, expires):
    ttl = max(1, int((expires - utcnow()).total_seconds()))
    redis_store.auth_call("set", f"auth:session:{sid}", str(user_id), ex=ttl)


def _audit(db, user_id, sid, jti, expires, ip_address=None, user_agent=None):
    db.add(RefreshToken(user_id=user_id, session_id=sid, jti=jti, expired_at=expires,
                        ip_address=ip_address, user_agent=user_agent[:512] if user_agent else None))


def start_session(db: Session, user_id: int, ip_address=None, user_agent=None) -> Token:
    redis_store.auth_call("ping")
    sid, jti = str(uuid4()), str(uuid4())
    expires = utcnow() + timedelta(days=7)
    db.add(AuthSession(id=sid, user_id=user_id, refresh_jti=jti, expired_at=expires))
    _audit(db, user_id, sid, jti, expires, ip_address, user_agent)
    db.commit()
    _cache_session(sid, user_id, expires)
    return _token_pair(user_id, sid, jti)


def rotate_tokens(db: Session, token: str, ip_address=None, user_agent=None) -> Token | None:
    claims = _decode(token, "refresh")
    if claims is None:
        return None
    redis_store.auth_call("ping")
    user_id = int(claims["sub"])
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    next_jti, expires = str(uuid4()), utcnow() + timedelta(days=7)
    # Conditional SQL update is atomic: only one concurrent request consumes a JTI.
    result = db.execute(update(AuthSession).where(
        AuthSession.id == claims["sid"], AuthSession.user_id == user_id,
        AuthSession.refresh_jti == claims["jti"], AuthSession.expired_at > utcnow(),
    ).values(refresh_jti=next_jti, expired_at=expires))
    if result.rowcount != 1:
        db.rollback()
        return None
    audit = db.execute(update(RefreshToken).where(
        RefreshToken.jti == claims["jti"], RefreshToken.revoked == False,
        RefreshToken.expired_at > utcnow(),
    ).values(revoked=True))
    if audit.rowcount != 1:
        db.rollback()
        return None
    _audit(db, user_id, claims["sid"], next_jti, expires, ip_address, user_agent)
    db.commit()
    _cache_session(claims["sid"], user_id, expires)
    return _token_pair(user_id, claims["sid"], next_jti)


def access_user_id(db: Session, token: str) -> int | None:
    claims = _decode(token, "access")
    if claims is None:
        return None
    cached = redis_store.auth_call("get", f"auth:session:{claims['sid']}")
    # Always consult authoritative SQL state, even on HIT: logout/disable must
    # still work when a Redis delete fails or a concurrent reader refills it.
    active = db.get(AuthSession, claims["sid"])
    if not active or str(active.user_id) != claims["sub"] or active.expired_at <= utcnow():
        return None
    if cached != claims["sub"]:
        _cache_session(active.id, active.user_id, active.expired_at)
    return active.user_id


def end_session(db: Session, token: str) -> bool:
    claims = _decode(token, "access")
    if claims is None:
        return False
    result = db.execute(delete(AuthSession).where(
        AuthSession.id == claims["sid"], AuthSession.user_id == int(claims["sub"]),
    ))
    db.execute(update(RefreshToken).where(RefreshToken.session_id == claims["sid"]).values(revoked=True))
    db.commit()
    from redis import RedisError
    try:
        redis_store.client.delete(f"auth:session:{claims['sid']}")
    except RedisError:
        pass  # SQL revocation is already durable; access still checks SQL.
    return result.rowcount == 1
