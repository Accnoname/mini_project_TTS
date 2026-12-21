# Ghi Chú Nhanh Để Không Bị Quên (`practice-fastapi`)

## 1. `dev` vs `prod` (Tại sao sửa code `dev` đổi ngay, `prod` không đổi?)
- **`dev` (`Dockerfile.dev`):** Gắn **Bind Mount** (`volumes: - .:/app`) + cờ `--reload` $\rightarrow$ container đọc trực tiếp file trên máy thật, sửa là thấy ngay.
- **`prod` (`Dockerfile.prod`):** Dùng `COPY . .` lúc `docker build` $\rightarrow$ đóng gói cứng code vào Image (read-only). Muốn đổi code phải `docker build` lại. Dùng `gunicorn` + nhiều `UvicornWorker` để chịu tải cao.

## 2. `RUN` vs `CMD` vs `ENTRYPOINT`
- **`RUN`:** Chạy **lúc `docker build`**, lưu kết quả (như thư viện đã cài) thành 1 Layer cứng trong Image. (Dùng để `pip install`, `apt-get install`).
- **`CMD`:** Chỉ ghi chú lệnh mặc định chạy **lúc `docker run`** (lúc build tốn `0B`). Dễ bị ghi đè nếu gõ thêm lệnh sau `docker run`.
- **`ENTRYPOINT`:** Khóa cứng lệnh chính lúc `docker run`; phần gõ thêm sau `docker run` sẽ nối làm tham số cho `ENTRYPOINT`.

## 3. Volume (`Bind mount` vs `Named volume`)
- Dữ liệu ghi trong container bình thường nằm ở `Thin R/W layer` $\rightarrow$ xóa container là mất.
- **`Bind mount` (`./code:/app`):** Gắn thư mục cụ thể trên máy thật vào container (dùng khi dev).
- **`Named volume` (`redis_data:/data`):** Docker tự quản lý vùng lưu trữ ngoài container (dùng cho Database).
  - `docker compose down`: Xóa container, **giữ lại** Volume.
  - `docker compose down -v`: Xóa container **VÀ xóa luôn** Volume (mất sạch dữ liệu!).

## 4. Docker Network trong Compose
- Mỗi container là 1 máy riêng (`Network Sandbox`). Bên trong container `api`, `localhost` là chính `api` (không phải `redis`!).
- Muốn `api` gọi sang `redis` trong cùng `docker-compose.yml`, dùng đúng **tên service**: `REDIS_HOST=redis`.
