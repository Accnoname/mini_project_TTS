from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import select

from database import SessionDep
from models.user_models import User
from schemas.user_schema import UserPublic
from utils.jwt_handler import decode_access_token

router = APIRouter(prefix="/users", tags=["users"])
bearer_scheme = HTTPBearer(auto_error=False)


# Dependency xác thực (Authentication):
# Tự động tách Bearer token từ Header `Authorization`, giải mã JWT và truy vấn User tương ứng trong DB.
def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    session: SessionDep,
) -> User:
    # Header WWW-Authenticate: Bearer là chuẩn HTTP báo cho client biết API yêu cầu Bearer Token.
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing access token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    subject = decode_access_token(credentials.credentials)
    if subject is None:
        raise unauthorized

    try:
        user_id = int(subject)
    except ValueError:
        raise unauthorized

    user = session.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


# Dependency phân quyền (Authorization):
# Phân biệt 401 (chưa đăng nhập / token lỗi) và 403 (đã đăng nhập nhưng không đủ quyền admin).
def require_admin(current_user: CurrentUser) -> User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


@router.get("/me", response_model=UserPublic)
def read_me(current_user: CurrentUser) -> UserPublic:
    return UserPublic(
        id=current_user.id,
        email=current_user.email,
        role=current_user.role,
    )


@router.get("/all", response_model=list[UserPublic])
def read_all_users(
    _admin: Annotated[User, Depends(require_admin)],
    session: SessionDep,
) -> list[UserPublic]:
    users = session.exec(select(User)).all()
    return [UserPublic(id=u.id, email=u.email, role=u.role) for u in users]
