from datetime import datetime, timezone
from sqlalchemy import DateTime
from sqlmodel import Field, Relationship, SQLModel


def utcnow():
    # MySQL DATETIME values are UTC without a timezone suffix.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Timestamps(SQLModel):
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime)
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime, sa_column_kwargs={"onupdate": utcnow})


class UserRole(SQLModel, table=True):
    __tablename__ = "user_roles"
    user_id: int = Field(foreign_key="users.id", primary_key=True, ondelete="CASCADE")
    role_id: int = Field(foreign_key="roles.id", primary_key=True, ondelete="CASCADE")


class RolePermission(SQLModel, table=True):
    __tablename__ = "role_permission"
    role_id: int = Field(foreign_key="roles.id", primary_key=True, ondelete="CASCADE")
    permission_id: int = Field(foreign_key="permissions.id", primary_key=True, ondelete="CASCADE")


class Role(Timestamps, table=True):
    __tablename__ = "roles"
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=50, unique=True)
    description: str | None = Field(default=None, max_length=255)
    permissions: list["Permission"] = Relationship(link_model=RolePermission, sa_relationship_kwargs={"lazy": "selectin"})


class Permission(Timestamps, table=True):
    __tablename__ = "permissions"
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=100)
    code: str = Field(max_length=100, unique=True)
    description: str | None = Field(default=None, max_length=255)


class User(Timestamps, table=True):
    __tablename__ = "users"
    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(max_length=255, unique=True)
    email: str = Field(max_length=255, unique=True)
    password_hash: str = Field(max_length=255)
    full_name: str | None = Field(default=None, max_length=255)
    is_active: bool = Field(default=True)
    roles: list[Role] = Relationship(link_model=UserRole, sa_relationship_kwargs={"lazy": "selectin"})

    @property
    def role(self) -> str:
        """Week-1 response compatibility; authorization uses permission tables."""
        return "admin" if any(r.name == "admin" for r in self.roles) else "user"
