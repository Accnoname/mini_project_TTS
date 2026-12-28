# Mini Project TTS

- [Tuần 1](https://github.com/Accnoname/mini_project_TTS/tree/tuan-1) · REST API, JWT và phân quyền.
- [Tuần 2](labs/week-02/practice-fastapi/) · Thực hành Docker Compose.
- [Tuần 3](https://github.com/Accnoname/mini_project_TTS/tree/tuan-3) · CRUD sản phẩm với MySQL và Alembic, cache Redis, đồng bộ MongoDB.

## Chạy tuần 3

Cần Python 3.13 và Docker. Chạy từ thư mục gốc bằng PowerShell.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m scripts.setup_env
docker compose --env-file .env.week3 -f docker-compose.week3.yml up -d --build --wait
python -m scripts.local scripts.seed_data --products 1000
python -m scripts.local scripts.seed_admin admin@example.com
```

Nhập mật khẩu khi tạo admin. Mở [Swagger](http://localhost:8013/docs) hoặc chạy demo từ Terminal.

```powershell
python -m scripts.demo --email admin@example.com
```

MongoDB Compass dùng `mongodb://localhost:27028/supermarket` để xem dữ liệu đồng bộ.

## Test

```powershell
python -m pytest -q
python -m scripts.run_integration
```
