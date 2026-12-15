from sqlmodel import Field, SQLModel


# `table=True` báo cho SQLModel biết class này ánh xạ thành 1 bảng thật trong Database (ORM Model),
# khác với Pydantic Schema chỉ dùng để validate dữ liệu vào/ra API.
class User(SQLModel, table=True):
    # `int | None = None` vì trước khi lưu vào DB thì chưa có id; DB sẽ tự tăng (auto-increment).
    id: int | None = Field(default=None, primary_key=True)
    # `index=True` giúp tìm kiếm theo email nhanh hơn; `unique=True` chặn trùng email ở tầng DB.
    email: str = Field(index=True, unique=True)
    # Tuyệt đối chỉ lưu mật khẩu đã băm (hash), không bao giờ lưu mật khẩu gốc (plaintext).
    hashed_password: str
    # Phân quyền cơ bản (RBAC): mặc định là "user", tài khoản quản trị sẽ là "admin".
    role: str = Field(default="user")
