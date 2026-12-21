# Tuần 2 · Thực hành Docker với FastAPI và Redis

Bài thực hành từ thư mục học `ghichep-docker/practice-fastapi`. Khi gọi `GET /api/visit`, Nginx chuyển yêu cầu tới FastAPI. FastAPI tăng bộ đếm trong Redis và trả số lượt hiện tại. Bài còn có một service MongoDB để thực hành volume và health check.

## Chạy thử

Từ thư mục này, chạy các lệnh sau bằng PowerShell với Docker Compose 2.24 trở lên.

```powershell
docker compose up --build -d --wait
Invoke-RestMethod http://localhost:8088/api/ping
Invoke-RestMethod http://localhost:8088/api/visit
Invoke-RestMethod http://localhost:8088/api/visit
docker compose down
```

Kết quả mong đợi là `pong` ở môi trường `dev` và hai giá trị `visits` liên tiếp. Redis dùng named volume nên bộ đếm tiếp tục từ giá trị cũ khi chạy lại. Nếu cổng 8088 đang bận, đặt `$env:LAB_HTTP_PORT = '18088'` và dùng cổng 18088 cho các lệnh gọi API.

Compose dùng `Dockerfile.dev` để tải lại code khi sửa. Để kiểm tra bản đóng gói nhiều giai đoạn, chạy `docker build -f Dockerfile.prod -t practice-fastapi:prod .`.

- [Ghi chép về image, lệnh Dockerfile, volume và network](LESSON_NOTES.md)
- [Tiến độ tự đánh giá khi làm bài](PROGRESS.md)
- [Bài tích hợp Tuần 2 với API xác thực và Next.js](../../../docs/week-02.md)
