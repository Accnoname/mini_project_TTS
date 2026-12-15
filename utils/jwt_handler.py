import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from jwt import InvalidTokenError

# Đọc biến môi trường từ file `.env` để không hardcode bí mật (SECRET_KEY) vào source code.
load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing. Copy .env.example to .env and set it.")

# Thuật toán ký đối xứng HS256 (dùng chung 1 SECRET_KEY để ký và xác thực).
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

# Blacklist lưu trong RAM các `jti` (JWT ID) đã bị thu hồi khi /logout.
# Lưu ý: dữ liệu trên RAM sẽ mất khi restart server -> Tuần 3 sẽ thay bằng Redis để lưu bền vững.
revoked_jtis: set[str] = set()


def _create_token(subject: str, token_type: str, expires_delta: timedelta) -> str:
    """Đóng gói và ký JWT với các claim chuẩn:
    - sub (Subject): định danh user (user.id).
    - type: phân biệt 'access' và 'refresh' để tránh lấy refresh_token đi gọi API thường.
    - jti (JWT ID): mã duy nhất của mỗi token, dùng để thu hồi (blacklist) khi logout.
    - iat (Issued At) & exp (Expiration): thời điểm tạo và hết hạn theo chuẩn UTC.
    """
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "type": token_type,
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + expires_delta,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_access_token(subject: str) -> str:
    return _create_token(
        subject=subject,
        token_type="access",
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(subject: str) -> str:
    return _create_token(
        subject=subject,
        token_type="refresh",
        expires_delta=timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str, expected_type: str = "access") -> dict | None:
    """Giải mã và xác thực JWT theo 4 lớp:
    1. Chữ ký hợp lệ & chưa hết hạn (jwt.decode tự kiểm tra exp).
    2. Đúng loại token mong muốn ('access' hay 'refresh').
    3. `jti` chưa nằm trong danh sách bị thu hồi (revoked_jtis).
    4. Có trường `sub` hợp lệ.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except InvalidTokenError:
        return None

    if payload.get("type") != expected_type:
        return None
    jti = payload.get("jti")
    if not isinstance(jti, str) or jti in revoked_jtis:
        return None
    if not isinstance(payload.get("sub"), str):
        return None
    return payload


def decode_access_token(token: str) -> str | None:
    payload = decode_token(token, expected_type="access")
    return payload["sub"] if payload else None


def revoke_token(token: str, expected_type: str = "access") -> bool:
    """Đưa `jti` của token vào blacklist để vô hiệu hóa token trước khi hết hạn."""
    payload = decode_token(token, expected_type=expected_type)
    if payload is None:
        return False
    revoked_jtis.add(payload["jti"])
    return True
