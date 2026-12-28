from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import select
from database import SessionDep
from models.user_models import User
from schemas.user_schema import UserPublic
from utils.jwt_handler import access_user_id

router = APIRouter(prefix="/users", tags=["users"])
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)], session: SessionDep) -> User:
    unauthorized = HTTPException(401, "Invalid or missing access token", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    user_id = access_user_id(session, credentials.credentials)
    user = session.get(User, user_id) if user_id is not None else None
    if user is None or not user.is_active:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permission(code: str):
    def check(current_user: CurrentUser):
        if not any(p.code == code for r in current_user.roles for p in r.permissions):
            raise HTTPException(403, f"Permission required: {code}")
        return current_user
    return check


def public_user(user):
    return UserPublic(id=user.id, email=user.email, role=user.role, username=user.username,
                      full_name=user.full_name, is_active=user.is_active)


@router.get("/me", response_model=UserPublic)
def read_me(current_user: CurrentUser):
    return public_user(current_user)


@router.get("/all", response_model=list[UserPublic])
def read_all_users(session: SessionDep, _admin: Annotated[User, Depends(require_permission("users.read"))],
                   offset: int = 0, limit: int = 100):
    from fastapi import HTTPException
    if offset < 0 or not 1 <= limit <= 100:
        raise HTTPException(422, "offset >= 0 and limit between 1 and 100 required")
    return [public_user(u) for u in session.exec(select(User).order_by(User.id).offset(offset).limit(limit)).all()]
