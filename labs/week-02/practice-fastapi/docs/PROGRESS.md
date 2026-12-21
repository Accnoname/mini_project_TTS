# Tiến Độ Học Docker (`practice-fastapi`)

Quy ước trạng thái:
- `[ ]` Chưa học
- `[~]` Đã xem / Làm theo hướng dẫn (cần ôn lại hoặc qua Checkpoint)
- `[x]` Đã hiểu bản chất & tự làm được (Passed Checkpoint)

## Tuần 2: DevOps & Docker
- [x] Khái niệm nền: VM vs Docker (`Namespaces`, `cgroups`), Image (Read-only, Layers, `OverlayFS`), Container (`Thin R/W layer`), Volume (`Bind mount` vs `Named volume`), Network (`docker0`, `bridge`, `Overlay`, `macvlan`)
- [x] `Dockerfile.dev` vs `Dockerfile.prod` (`RUN` vs `CMD`, `COPY` layer cache, Multi-stage build, `.dockerignore`)
- [x] Docker Volume: hiểu `Bind mount` (dev auto-reload) vs `Named volume` (`redis_data`, `docker compose down` vs `down -v`)
- [~] Docker Compose & Network: nối `api` $\rightarrow$ `redis` bằng tên service (`REDIS_HOST=redis`), `healthcheck` — *cần tự viết lại `docker-compose.yml` không nhìn mẫu*
- [~] Nginx Reverse Proxy: `proxy_pass http://api:8000/` — *cần tự sửa/viết `nginx.conf` và test `http://localhost:8088/api/visit`*
- [~] Bổ sung container Next.js 15, MySQL và cấu hình Compose production. Frontend ở `/`, API ở `/api/` — *cần tự chạy lại dev/prod và giải thích luồng kết nối từ trình duyệt đến Redis, MySQL*
