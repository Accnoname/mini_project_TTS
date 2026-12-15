from pydantic import BaseModel, EmailStr, Field


# Schema (DTO) dùng Pydantic để validate dữ liệu Request/Response, tách biệt khỏi Model DB.
# Nhờ tách riêng: ta kiểm soát được đầu vào (min_length) và không bao giờ lộ `hashed_password` ra ngoài.
class UserRegister(BaseModel):
    email: EmailStr  # Tự động kiểm tra đúng định dạng email
    password: str = Field(min_length=8)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserPublic(BaseModel):
    """Dữ liệu user an toàn để trả về cho client (đã lược bỏ hashed_password)."""
    id: int
    email: EmailStr
    role: str
