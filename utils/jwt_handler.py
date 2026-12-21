import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from dotenv import load_dotenv
from jwt import InvalidTokenError
from sqlalchemy import delete, update
from sqlmodel import Session

from models.auth_session import AuthSession
from schemas.token_schema import Token

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing. Copy .env.example to .env and set it.")

ALGORITHM = "HS256"


def _token_pair(user_id: int, sid: str, refresh_jti: str) -> Token:
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "sid": sid, "iat": now}

    def encode(kind: str, jti: str, lifetime: timedelta) -> str:
        payload = {**claims, "type": kind, "jti": jti, "exp": now + lifetime}
        return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    return Token(
        access_token=encode("access", str(uuid4()), timedelta(minutes=30)),
        refresh_token=encode("refresh", refresh_jti, timedelta(days=7)),
    )


def _decode(token: str, kind: str) -> dict | None:
    try:
        claims = jwt.decode(
            token, SECRET_KEY, algorithms=[ALGORITHM],
            options={"require": ["exp", "iat", "sub", "sid", "jti", "type"]},
        )
    except InvalidTokenError:
        return None
    if claims["type"] != kind or not claims["sub"].isascii() or not claims["sub"].isdecimal():
        return None
    if not all(isinstance(claims[key], str) and claims[key] for key in ("sid", "jti")):
        return None
    return claims


def start_session(db: Session, user_id: int) -> Token:
    sid, refresh_jti = str(uuid4()), str(uuid4())
    pair = _token_pair(user_id, sid, refresh_jti)
    db.add(AuthSession(id=sid, user_id=user_id, refresh_jti=refresh_jti))
    db.commit()
    return pair


def rotate_tokens(db: Session, token: str) -> Token | None:
    claims = _decode(token, "refresh")
    if claims is None:
        return None
    user_id = int(claims["sub"])
    next_jti = str(uuid4())
    # Consume the current refresh ID and replace it in one conditional write.
    result = db.execute(update(AuthSession).where(
        AuthSession.id == claims["sid"], AuthSession.user_id == user_id,
        AuthSession.refresh_jti == claims["jti"],
    ).values(refresh_jti=next_jti))
    if result.rowcount != 1:
        db.rollback()
        return None
    pair = _token_pair(user_id, claims["sid"], next_jti)
    db.commit()
    return pair


def access_user_id(db: Session, token: str) -> int | None:
    claims = _decode(token, "access")
    if claims is None:
        return None
    active = db.get(AuthSession, claims["sid"])
    return active.user_id if active and str(active.user_id) == claims["sub"] else None


def end_session(db: Session, token: str) -> bool:
    claims = _decode(token, "access")
    if claims is None:
        return False
    result = db.execute(delete(AuthSession).where(
        AuthSession.id == claims["sid"], AuthSession.user_id == int(claims["sub"]),
    ))
    db.commit()
    return result.rowcount == 1
