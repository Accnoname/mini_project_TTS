# Tuần 2 · Thực hành Docker với FastAPI và Redis

Bài thực hành từ thư mục học `ghichep-docker/practice-fastapi`. Nginx chuyển `/` tới frontend Next.js 15 và `/api/` tới FastAPI. API tăng bộ đếm trong Redis ở `/api/visit` và kiểm tra MySQL bằng truy vấn `SELECT 1` ở `/api/database`. MongoDB có volume và health check riêng.

## Cấu trúc thư mục

```text
practice-fastapi/
├── backend/                 # FastAPI, thư viện Python và Dockerfile API
├── frontend/                # Next.js và Dockerfile frontend
├── nginx/                   # Cấu hình chuyển tiếp request
├── docs/                    # Ghi chép và tiến độ học
├── .env.example             # Mẫu biến môi trường
├── docker-compose.yml       # Môi trường dev
└── docker-compose.prod.yml  # Môi trường production
```

Các lệnh Compose được chạy từ thư mục `practice-fastapi`.

## Chuẩn bị cấu hình

Chạy từ thư mục này. Lần cài đầu, sao chép `.env.example` thành `.env`, điền hai mật khẩu riêng cho `MYSQL_PASSWORD` và `MYSQL_ROOT_PASSWORD`. Có thể tạo từng giá trị bằng `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

```powershell
Copy-Item .env.example .env
```

Compose tạo database và user MySQL trong lần khởi động đầu tiên. Giữ cấu hình mật khẩu khớp với dữ liệu trong volume khi khởi động lại.

## Chạy thử

Từ thư mục này, chạy các lệnh sau bằng PowerShell với Docker Compose 2.24 trở lên.

```powershell
docker compose up --build -d --wait
Invoke-RestMethod http://localhost:8088/api/ping
Invoke-RestMethod http://localhost:8088/api/visit
Invoke-RestMethod http://localhost:8088/api/visit
Invoke-RestMethod http://localhost:8088/api/database
docker compose down
```

Kết quả mong đợi là `pong` ở môi trường `dev` và hai giá trị `visits` liên tiếp. Redis dùng named volume nên bộ đếm tiếp tục từ giá trị cũ khi chạy lại. Nếu cổng 8088 đang bận, đặt `$env:LAB_HTTP_PORT = '18088'` và dùng cổng 18088 cho các lệnh gọi API.

Mở http://localhost:8088 rồi bấm **Kiểm tra kết nối**. Trang hiển thị lượt truy cập Redis và trạng thái MySQL. Swagger nằm tại http://localhost:8088/api/docs.

Compose dev dùng `backend/Dockerfile.dev` cho API và target `dev` cho frontend để tải lại code khi sửa.
Hai dịch vụ dùng polling để nhận thay đổi file qua bind mount trên Docker Desktop cho Windows.

## Chạy production

`docker-compose.prod.yml` chạy độc lập với sáu service gồm Nginx, frontend, API, MySQL, Redis và MongoDB. API dùng `backend/Dockerfile.prod`, frontend dùng bản build standalone. MySQL, Redis và MongoDB lưu dữ liệu vào named volume. Chỉ Nginx mở cổng trên máy chủ.

```powershell
docker compose -f docker-compose.prod.yml up --build -d --wait
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml exec nginx nginx -t
docker compose -f docker-compose.prod.yml down
```

Dùng cùng các địa chỉ kiểm tra như bản dev. Dừng bản dev trước khi chuyển sang prod để nhường cổng 8088. Lệnh `down` giữ lại volume.

- [Ghi chép về image, lệnh Dockerfile, volume và network](docs/LESSON_NOTES.md)
- [Tiến độ tự đánh giá khi làm bài](docs/PROGRESS.md)
