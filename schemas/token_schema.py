from pydantic import BaseModel


class Token(BaseModel):
    """Cấu trúc JWT 2 tầng trả về sau khi login hoặc refresh thành công."""
    access_token: str   # Token ngắn hạn dùng để gọi các API cần bảo vệ
    refresh_token: str  # Token dài hạn chỉ dùng để xin cấp lại access_token mới
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    """Payload client gửi lên endpoint /auth/token/refresh."""
    refresh_token: str
