import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from database import SessionDep
from models.user_models import User
from schemas.token_schema import RefreshTokenRequest, Token
from schemas.user_schema import UserLogin, UserPublic, UserRegister
from utils.jwt_handler import (
    create_access_token,
    create_refresh_token,
    decode_token,
    revoke_token,
)
from utils.passwork_hash import hash_password, verify_password

logger = logging.getLogger("auth_api")
router = APIRouter(prefix="/auth", tags=["auth"])
bearer_scheme = HTTPBearer(auto_error=False)


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
)
def register(data: UserRegister, session: SessionDep) -> UserPublic:
    email = str(data.email)
    existing_user = session.exec(select(User).where(User.email == email)).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    user = User(
        email=email,
        hashed_password=hash_password(data.password),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )
    session.refresh(user)
    logger.info("Registered new user id=%s email=%s", user.id, user.email)

    return UserPublic(id=user.id, email=user.email, role=user.role)


@router.post("/login", response_model=Token)
def login(data: UserLogin, session: SessionDep) -> Token:
    email = str(data.email)
    user = session.exec(select(User).where(User.email == email)).first()
    if user is None or not verify_password(data.password, user.hashed_password):
        logger.warning("Failed login attempt for email=%s", email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    access_token = create_access_token(subject=str(user.id))
    refresh_token = create_refresh_token(subject=str(user.id))
    logger.info("User logged in id=%s", user.id)
    return Token(access_token=access_token, refresh_token=refresh_token)


@router.post("/token/refresh", response_model=Token)
def refresh_token(data: RefreshTokenRequest, session: SessionDep) -> Token:
    payload = decode_token(data.refresh_token, expected_type="refresh")
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    try:
        user_id = int(payload["sub"])
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
        )

    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    new_access_token = create_access_token(subject=str(user.id))
    new_refresh_token = create_refresh_token(subject=str(user.id))
    logger.info("Refreshed token for user id=%s", user.id)
    return Token(access_token=new_access_token, refresh_token=new_refresh_token)


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    if credentials is None or not revoke_token(credentials.credentials, expected_type="access"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing access token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    logger.info("User logged out (token revoked)")
    return {"message": "Logged out successfully"}
