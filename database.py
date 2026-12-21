import os
from typing import Annotated

from dotenv import load_dotenv
from sqlalchemy import URL
from fastapi import Depends
from sqlmodel import Session, SQLModel, create_engine

# Bắt buộc import model ở đây để SQLModel đăng ký bảng vào metadata trước khi gọi create_all().
from models.auth_session import AuthSession as _AuthSession  # noqa: F401
from models.user_models import User as _User  # noqa: F401


load_dotenv()
if os.getenv("MYSQL_HOST"):
    database_url = URL.create(
        "mysql+pymysql", username="auth_app", password=os.environ["MYSQL_PASSWORD"],
        host=os.environ["MYSQL_HOST"], database="auth",
    )
    engine = create_engine(database_url, pool_pre_ping=True)
else:
    engine = create_engine("sqlite:///./auth.db", connect_args={"check_same_thread": False})


def create_db_and_tables() -> None:
    """Tạo file DB và toàn bộ bảng nếu chưa tồn tại (không ghi đè bảng đã có)."""
    SQLModel.metadata.create_all(engine)


def get_session():
    """Dependency cung cấp DB Session theo từng request.
    Dùng `yield` giúp tự động mở session trước khi vào API và đóng session sau khi API trả kết quả.
    """
    with Session(engine) as session:
        yield session


# Type alias dùng Annotated để các router chỉ cần viết `session: SessionDep` thay vì lặp lại `Depends(get_session)`.
SessionDep = Annotated[Session, Depends(get_session)]
