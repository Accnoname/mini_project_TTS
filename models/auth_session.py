from datetime import datetime
from sqlalchemy import DateTime, Index
from sqlmodel import Field, SQLModel
from models.user_models import utcnow


class AuthSession(SQLModel, table=True):
    __tablename__ = "auth_sessions"
    id: str = Field(primary_key=True, max_length=36)
    user_id: int = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    refresh_jti: str = Field(max_length=36)
    expired_at: datetime = Field(sa_type=DateTime)


class RefreshToken(SQLModel, table=True):
    __tablename__ = "refresh_tokens"
    __table_args__ = (Index("ix_refresh_session_revoked", "session_id", "revoked"),)
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    # Retain audit metadata after logout deletes the session.
    session_id: str = Field(max_length=36)
    jti: str = Field(max_length=36, unique=True)
    revoked: bool = Field(default=False)
    ip_address: str | None = Field(default=None, max_length=45)
    user_agent: str | None = Field(default=None, max_length=512)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime)
    expired_at: datetime = Field(sa_type=DateTime)
