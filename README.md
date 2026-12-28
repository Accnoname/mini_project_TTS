# Mini Project TTS

| Tuần | Nội dung | Nhánh và hướng dẫn |
| --- | --- | --- |
| 1 | REST API, xác thực JWT và phân quyền | [tuan-1](https://github.com/Accnoname/mini_project_TTS/tree/tuan-1) · [Ghi chép](docs/week-01.md) |
| 2 | Thực hành Docker Compose, Next.js, FastAPI và Nginx | [tuan-2](https://github.com/Accnoname/mini_project_TTS/tree/tuan-2) · [Lab Docker](labs/week-02/practice-fastapi/) |
| 3 | CRUD MySQL, Alembic, RBAC, Redis cache và đồng bộ MongoDB | [tuan-3](https://github.com/Accnoname/mini_project_TTS/tree/tuan-3) · Hướng dẫn bên dưới |

Nhánh `main` tổng hợp các tuần đã hoàn thành. Backend ở thư mục gốc là bản tuần 3.

## Chạy tuần 3

Từ thư mục gốc, mở Docker Desktop và chạy các lệnh sau trong PowerShell với Python 3.13. Bỏ qua bước tạo venv nếu đã có `.venv`.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m scripts.setup_env
docker compose --env-file .env.week3 -f docker-compose.week3.yml up -d --build --wait
python -m scripts.local scripts.seed_data --products 1000
python -m scripts.local scripts.seed_admin admin@example.com
```

Compose chạy migration trước khi khởi động API và worker. `setup_env` tạo mật khẩu local trong `.env.week3` ở lần chạy đầu. Lệnh tạo admin hỏi mật khẩu. Với tài khoản đã tồn tại, dùng mật khẩu đã đặt trước đó.

| Công cụ | Địa chỉ mặc định |
| --- | --- |
| Swagger | [http://localhost:8013/docs](http://localhost:8013/docs) |
| MySQL Workbench hoặc DBeaver | `127.0.0.1:13316`, database và user `supermarket`, mật khẩu `MYSQL_PASSWORD` trong `.env.week3` |
| MongoDB Compass | `mongodb://localhost:27028/supermarket` |
| Redis | `127.0.0.1:16389` |

## Demo với mentor

```powershell
python -m scripts.demo --email admin@example.com
```

Script chạy qua API thật, tạo một danh mục và sản phẩm demo, rồi xóa sản phẩm đó cuối lượt chạy. Có thể trình bày từng phần trên Swagger theo thứ tự sau.

| Bước | Thao tác | Kết quả cần chỉ ra |
| --- | --- | --- |
| Phân quyền | Đăng nhập qua `POST /login`, dán access token vào **Authorize**. Thử `POST /products` bằng admin rồi bằng user thường. | Admin nhận `201`. User thường nhận `403`. |
| CRUD | Tạo sản phẩm trong một danh mục có sẵn, xem chi tiết, sửa tồn kho và thử thêm lại SKU trùng. | Thay đổi có trong MySQL. SKU trùng trả `409`. |
| Cache | Gọi cùng một `GET /products` hai lần trong 30 giây sau khi tạo sản phẩm. Sửa sản phẩm rồi gọi lại. | Header `X-Cache` lần lượt là `MISS`, `HIT`, `MISS`. |
| Đồng bộ | Gọi `POST /admin/sync`, tìm SKU trong `products` trên Compass và xem `sync_logs`. Xóa sản phẩm qua API rồi chạy sync lại. | MongoDB phản ánh thao tác thêm, sửa và xóa từ MySQL. Worker có lịch chạy hằng ngày lúc 02:00 giờ Việt Nam. |
| Thu hồi phiên | Đổi refresh token một lần, thử dùng lại token cũ, sau đó logout và gọi `GET /users/me`. | Refresh token đã dùng và phiên đã logout đều bị từ chối `401`. |

Ví dụ payload cho `POST /products`, thay `category_id` bằng ID lấy từ `GET /categories` và chọn SKU, slug chưa dùng.

```json
{"sku":"RICE-001","name":"Gạo 1 kg","slug":"gao-1-kg","price":"25000.00","category_id":1,"stock":10}
```

Xem revision hiện tại và log worker trong Terminal.

```powershell
docker compose --env-file .env.week3 -f docker-compose.week3.yml exec api alembic current
docker compose --env-file .env.week3 -f docker-compose.week3.yml logs --tail 20 worker
```

## Kiểm thử và benchmark

```powershell
python -m pytest -q
python -m scripts.run_integration
python -m scripts.local scripts.benchmark --requests 100 --output artifacts/week3-benchmark
```

Integration test chạy với MySQL, Redis và MongoDB từ Compose, dùng dữ liệu thử nghiệm riêng. Benchmark ghi kết quả vào thư mục local `artifacts/`.

- [Kiến trúc và luồng dữ liệu](docs/WEEK3_ARCHITECTURE.md)
- [Kết quả kiểm thử và benchmark tóm tắt](docs/WEEK3_TEST_REPORT.md)
- [Câu hỏi ôn tập trước demo](docs/WEEK3_REVIEW.md)

Dừng container và giữ dữ liệu bằng `docker compose --env-file .env.week3 -f docker-compose.week3.yml down`.
