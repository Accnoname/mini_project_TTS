# mini_project_TTS

Mini Project Tuần 1 — RESTful Auth API sử dụng **FastAPI**, **SQLModel**, **Argon2** và **JWT 2 tầng** (`access_token` + `refresh_token`).

## Cài đặt & Chạy

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # Điền SECRET_KEY vào .env
uvicorn main:app --reload
```

Mở Swagger UI tại: `http://127.0.0.1:8000/docs`

## Danh sách API

| Endpoint | Method | Auth | Mô tả |
| :--- | :---: | :---: | :--- |
| `/ping` | `GET` | Không | Kiểm tra server hoạt động |
| `/auth/register` | `POST` | Không | Đăng ký tài khoản mới |
| `/auth/login` | `POST` | Không | Đăng nhập, trả `access_token` + `refresh_token` |
| `/auth/token/refresh` | `POST` | Không | Cấp lại cặp token mới từ `refresh_token` |
| `/auth/logout` | `POST` | Bearer JWT | Đăng xuất & thu hồi `access_token` |
| `/users/me` | `GET` | Bearer JWT | Lấy thông tin user hiện tại |
| `/users/all` | `GET` | Bearer JWT (`admin`) | Lấy danh sách toàn bộ user |
