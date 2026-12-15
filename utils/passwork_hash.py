from pwdlib import PasswordHash

# Khởi tạo bộ băm Argon2 (thuật toán khuyến nghị hiện nay, chống brute-force bằng GPU tốt hơn bcrypt).
# Hashing là hàm MỘT CHIỀU: không thể giải ngược lại mật khẩu gốc, tự động kèm salt ngẫu nhiên.
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Biến mật khẩu thô thành chuỗi hash an toàn để lưu vào Database."""
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """So khớp mật khẩu người dùng nhập lúc login với chuỗi hash lưu trong Database."""
    return password_hash.verify(plain_password, hashed_password)
