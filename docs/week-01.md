# Tuần 1 · REST API xác thực

> Đây là ghi chép phiên bản tuần 1. Backend hiện đã nâng cấp database ở tuần 3; dùng [README hiện tại](../README.md) để migrate, seed và chạy. File auth.db cũ được giữ nguyên và có importer tường minh.

FastAPI, SQLModel, SQLite, Argon2 và JWT. Tài khoản và phiên đăng nhập được lưu trong `auth.db`.

## Chạy trên máy

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(48))" | Out-File -Encoding ascii .env
uvicorn main:app --reload
```

Lệnh tạo `.env` dành cho lần cài đầu. Giữ nguyên khóa khi khởi động lại. Mở Swagger tại http://127.0.0.1:8000/docs.

## Kiểm tra theo góp ý của mentor

| Thao tác | Route | Kết quả |
| --- | --- | --- |
| Kiểm tra server | `GET /ping` | Trả về pong |
| Đăng ký | `POST /register` | Tạo user với email và password |
| Đăng nhập | `POST /login` | Trả access token và refresh token cho một phiên |
| Đổi token | `POST /token/refresh` | Gửi JSON với trường `refresh_token`. Mỗi refresh token chỉ dùng được một lần |
| Xem hồ sơ | `GET /users/me` | Cần access token dạng Bearer |
| Đăng xuất | `POST /logout` | Gửi Bearer access token. Thu hồi mọi token của phiên, kể cả sau khi khởi động lại |
| Xem người dùng | `GET /users/all` | Admin nhận 200, user thường nhận 403 |

Các route xác thực cũ dưới `/auth` vẫn hoạt động. Sau khi nâng cấp từ bản lưu blacklist trên RAM, người dùng đăng nhập lại một lần để lấy token có mã phiên.

Tạo tài khoản admin bằng lệnh dưới đây, nhập mật khẩu tại dấu nhắc rồi đăng nhập qua `POST /login`. Có thể chạy lại với cùng email admin. Email đã đăng ký với vai trò user sẽ được giữ nguyên.

```powershell
python -m scripts.seed_admin admin@example.com
python -m pytest -q
```

Bộ test dùng SQLite tạm để kiểm tra hai yêu cầu refresh đồng thời, thu hồi token sau khi mở lại ứng dụng, sự độc lập giữa các phiên và quyền truy cập của admin.
