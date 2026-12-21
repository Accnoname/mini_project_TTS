# Tuần 2 · Chạy ứng dụng qua Docker Compose

Trước khi tích hợp, mình đã thực hành Dockerfile, volume và reverse proxy bằng một API đếm lượt truy cập. [Bài thực hành Docker và ghi chép](../labs/week-02/practice-fastapi/)

Trình duyệt đi qua Nginx để mở Next.js ở `/` và gọi lại FastAPI Tuần 1 ở `/api/`. MySQL lưu user và phiên đăng nhập. MongoDB và Redis chạy trên mạng nội bộ, có volume và health check riêng để dùng cho các bài tiếp theo.

## Khởi động

Chạy từ thư mục gốc với Docker Compose v2 hỗ trợ `include`. Lần đầu, sao chép `.env.example` thành `.env`. Nếu đã có `.env` từ Tuần 1, giữ khóa hiện tại và bổ sung các biến còn thiếu theo mẫu. Tạo giá trị riêng cho từng khóa và mật khẩu bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Cổng HTTP mặc định là 8082, có thể đổi bằng `HTTP_PORT`.

```powershell
docker compose -f docker-compose.prod.yml up --build -d --wait
docker compose -f docker-compose.prod.yml ps
```

| Địa chỉ mặc định | Kiểm tra |
| --- | --- |
| http://localhost:8082/ | Tạo tài khoản, đăng nhập để xem email và vai trò rồi đăng xuất |
| http://localhost:8082/api/ping | FastAPI trả về pong |
| http://localhost:8082/api/docs | Swagger cho biết các route xác thực và cho phép thử trực tiếp qua Nginx |

Tạo tài khoản admin trong MySQL của stack, sau đó đăng nhập bằng tài khoản đó để gọi `GET /api/users/all`.

```powershell
docker compose -f docker-compose.prod.yml exec backend python -m scripts.seed_admin admin@example.com
docker compose -f docker-compose.prod.yml exec nginx nginx -t
```

## Phát triển

Bổ sung cấu hình dev để sửa trực tiếp mã nguồn FastAPI và giao diện Next.js với chế độ tự tải lại. Bản prod đóng gói giao diện bằng `next build` và chạy bản standalone.

```powershell
docker compose -f docker-compose.prod.yml -f docker-compose.dev.yml up --build -d --wait
```

Dừng stack bằng `docker compose -f docker-compose.prod.yml down`. Volume giữ dữ liệu cho lần chạy sau. Tài khoản tạo trong SQLite khi chạy trực tiếp trên máy và tài khoản trong MySQL thuộc hai cơ sở dữ liệu riêng.
