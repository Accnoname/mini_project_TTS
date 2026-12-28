import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from database import SessionDep
from models.user_models import Role, User
from schemas.token_schema import RefreshTokenRequest, Token
from schemas.user_schema import UserLogin, UserPublic, UserRegister
from utils.jwt_handler import end_session, rotate_tokens, start_session
from utils.password_hash import hash_password, verify_password

logger = logging.getLogger("auth_api")
router = APIRouter(tags=["auth"])
bearer_scheme = HTTPBearer(auto_error=False)


@router.post("/register", response_model=UserPublic, status_code=201)
def register(data: UserRegister, session: SessionDep):
    role = session.exec(select(Role).where(Role.name == "user")).first()
    if role is None:
        raise HTTPException(503, "Run the RBAC seed before registering users")
    user = User(email=str(data.email), username=data.username or str(data.email),
                full_name=data.full_name, password_hash=hash_password(data.password), roles=[role])
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Email or username is already registered") from None
    session.refresh(user)
    logger.info("Registered user id=%s", user.id)
    return UserPublic(id=user.id, email=user.email, role=user.role, username=user.username, full_name=user.full_name)


@router.post("/login", response_model=Token)
def login(data: UserLogin, request: Request, session: SessionDep):
    user = session.exec(select(User).where(User.email == str(data.email))).first()
    if user is None or not verify_password(data.password, user.password_hash) or not user.is_active:
        raise HTTPException(401, "Invalid email or password")
    return start_session(session, user.id, request.client.host if request.client else None, request.headers.get("user-agent"))


@router.post("/token/refresh", response_model=Token)
def refresh_token(data: RefreshTokenRequest, request: Request, session: SessionDep):
    pair = rotate_tokens(session, data.refresh_token, request.client.host if request.client else None, request.headers.get("user-agent"))
    if pair is None:
        raise HTTPException(401, "Invalid or expired refresh token")
    return pair


@router.post("/logout")
def logout(session: SessionDep, credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)):
    if credentials is None or not end_session(session, credentials.credentials):
        raise HTTPException(401, "Invalid or missing access token", headers={"WWW-Authenticate": "Bearer"})
    return {"message": "Logged out successfully"}
