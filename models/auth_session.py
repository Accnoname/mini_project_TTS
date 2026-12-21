from sqlmodel import Field, SQLModel


class AuthSession(SQLModel, table=True):
    id: str = Field(primary_key=True, max_length=36)
    user_id: int = Field(foreign_key="user.id", index=True)
    refresh_jti: str = Field(max_length=36)
