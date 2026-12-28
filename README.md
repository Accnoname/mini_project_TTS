# Mini Project TTS

Repository tổng hợp bài tập backend theo tuần. **`main` là bản tích hợp các tuần đã hoàn thành**, không phải nhánh riêng của tuần 2. Backend ở thư mục gốc hiện là phiên bản tuần 3, tiếp tục cung cấp các API authentication từ tuần 1. Lab Docker tuần 2 nằm riêng trong `labs/week-02/practice-fastapi/`.

| Bài tập | Nhánh riêng | Nội dung để mentor review | Hướng dẫn chạy |
| --- | --- | --- | --- |
| Tuần 1 · REST API | [tuan-1](https://github.com/Accnoname/mini_project_TTS/tree/tuan-1) | Đăng ký, đăng nhập, đổi token một lần, đăng xuất, phân quyền admin và test. | [Ghi chép tuần 1](docs/week-01.md) |
| Tuần 2 · Thực hành Docker | [tuan-2](https://github.com/Accnoname/mini_project_TTS/tree/tuan-2) | Next.js 15, FastAPI, MySQL, Redis, MongoDB và Nginx. Compose dev/prod, frontend ở `/`, API ở `/api/`. | [Chạy lab Docker](labs/week-02/practice-fastapi/) |
| Tuần 3 · Database Layer | [tuan-3](https://github.com/Accnoname/mini_project_TTS/tree/tuan-3) | MySQL ORM + Alembic, User–Role–Permission, Redis cache 30 giây, daily sync sang MongoDB, benchmark và test. | Hướng dẫn bên dưới |

Các nhánh tuần được giữ lại để xem đúng phiên bản đã nộp; không ghi đè lịch sử giữa các tuần. Giao diện/AI thử nghiệm không thuộc bài nộp backend tuần 3 và được lưu riêng tại nhánh local `wip/tuan-3-ui`.

## Chạy tuần 3

Bản tích hợp trên `main` chạy trực tiếp theo hướng dẫn dưới đây. Nếu muốn xem riêng phần bàn giao tuần 3, chuyển sang nhánh **`tuan-3`**:

```powershell
git switch tuan-3
```

Thực hiện từ thư mục gốc repository bằng PowerShell, Python 3.13 và Docker Desktop đang chạy. Lab tuần 2 có Compose riêng và được giữ nguyên.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m scripts.setup_env
docker compose --env-file .env.week3 -f docker-compose.week3.yml up -d --build --wait
docker compose --env-file .env.week3 -f docker-compose.week3.yml ps
python -m scripts.local scripts.seed_data --products 1000
python -m scripts.local scripts.seed_admin admin@example.com
```

Nếu chưa có `.venv`, tạo trước bằng `py -3.13 -m venv .venv`. Lệnh seed admin hỏi mật khẩu, không ghi mật khẩu vào file. Seed có thể chạy lại; email user thường không được tự nâng thành admin. `setup_env` tạo `.env.week3` với secret ngẫu nhiên và giữ nguyên file nếu đã tồn tại. File này được gitignore. Giữ mật khẩu khớp với volume sau lần khởi tạo đầu.

Mở [Swagger tuần 3](http://localhost:8013/docs). Cổng API là **8013**, MySQL **13316**, Redis **16389**, MongoDB **27028** trên loopback; có thể đổi trong `.env.week3`. Trong Docker, API vẫn kết nối bằng tên service `mysql:3306`, `redis:6379`, `mongo:27017`.

Kết nối MongoDB Compass bằng **`mongodb://localhost:27028/supermarket`**. Database chứa `products`, `sync_logs`, `sync_state` sau lần sync đầu tiên. `mongodb://localhost:27017/` là một server/cổng khác; tạo thư mục project mới không xóa dữ liệu MongoDB cũ. Volume tuần 3 có tên bắt đầu bằng `auth-week3_week3_`, tách khỏi volume các lab khác.

Chạy dev có reload bằng cách thêm `-f docker-compose.week3.dev.yml` sau file Compose chính. Bản mặc định dùng image runtime, user thường, không reload. `migrate` chạy Alembic trước API và worker; worker là tiến trình riêng, không chạy bên trong mỗi Uvicorn worker.

## Demo API

```powershell
python -m scripts.demo --email admin@example.com
```

Script hỏi mật khẩu rồi demo qua HTTP thật: login, profile, tạo danh mục/sản phẩm, MISS → HIT, cập nhật và invalidation, xung đột SKU, sync, xóa và sync lại, refresh một lần, logout và từ chối token đã thu hồi. Script xóa sản phẩm do nó tạo, giữ danh mục demo có tên riêng. Token không được in ra màn hình.

| Method | Endpoint | Quyền / nội dung |
| --- | --- | --- |
| POST | `/register` | email, password; username/full_name tùy chọn. Từ chối trường role/roles lạ |
| POST | `/login` | Trả access token 30 phút + refresh token 7 ngày |
| POST | `/token/refresh` | JSON `refresh_token`; rotation một lần |
| POST | `/logout` | Bearer access token; thu hồi cả phiên trong SQL |
| GET | `/users/me`, `/users/all` | Đăng nhập / permission `users.read` |
| GET | `/categories` | Danh mục, có parent_id; offset/limit |
| POST | `/categories` | `categories.create` |
| GET | `/products` | Public; page, size ≤ 100, category_id, search, status |
| GET | `/products/{id}` | Chi tiết sản phẩm, public |
| POST | `/products` | `products.create` |
| PATCH | `/products/{id}` | `products.update`; chỉ gửi trường cần đổi |
| DELETE | `/products/{id}` | `products.delete`; trả 204 |
| POST | `/admin/sync` | `sync.run`; chạy ngay để demo |
| GET | `/ping`, `/ready` | Liveness / kiểm tra kết nối ba dịch vụ |

Các route xác thực dưới `/auth` vẫn tương thích. Ví dụ tạo sản phẩm sau khi tạo category có ID 1:

```json
{"sku":"RICE-001","name":"Gạo 1 kg","slug":"gao-1-kg","price":"25000.00","cost_price":"18000.00","category_id":1,"stock":10,"attributes":{"weight":"1kg"},"status":"active"}
```

Giá dùng chuỗi thập phân để giữ chính xác. SKU/slug UNIQUE, tiền DECIMAL(12,2), stock không âm, status chỉ nhận active/inactive/archived. PATCH cho phép xóa description/image_url bằng null; các trường bắt buộc không nhận null. Lỗi được bọc trong `error`; 401 chưa xác thực, 403 thiếu permission, 404 không tồn tại, 409 xung đột, 422 dữ liệu sai, 503 dịch vụ session không sẵn sàng.

Lỗi 404/405 do framework cũng theo định dạng `error`. Khi truy vấn database thất bại, API trả 503 với thông báo chung; response không chứa SQL hoặc tham số truy vấn.

## Migration và dữ liệu tuần 1

Schema được quản lý bằng Alembic, không tạo bảng trong startup:

```powershell
docker compose --env-file .env.week3 -f docker-compose.week3.yml run --rm migrate
docker compose --env-file .env.week3 -f docker-compose.week3.yml exec api alembic current
```

Revision `0001` tạo các bảng; `0002` thực sự ALTER products để thêm image_url. Kiểm thử upgrade → downgrade → upgrade chạy trên database tạm bằng bộ test bên dưới. Chỉ downgrade database thử nghiệm: downgrade `0002` làm mất cột ảnh, downgrade về base xóa schema. Không downgrade database đang sử dụng.

`auth.db` tuần 1 được giữ nguyên. Backend mới mặc định dùng `week3.db` nếu chạy Python trực tiếp; môi trường Compose dùng MySQL. Có thể nhập tài khoản cũ sang MySQL một cách tường minh:

```powershell
python -m scripts.local scripts.import_legacy .\auth.db
```

Importer chỉ đọc file nguồn, giữ password hash và vai trò, bỏ qua email đã tồn tại. ID mới được cấp trong database đích; phiên JWT cũ cần đăng nhập lại. Cách này tránh tự động sửa hoặc ghi đè file SQLite đang học. Nếu chọn chạy SQLite cục bộ, cấu hình `.env`, chạy `alembic upgrade head` và `python -m scripts.seed_data` trước Uvicorn; auth vẫn cần Redis thật. Lệnh `scripts.local` nạp các endpoint localhost từ `.env.week3` trước khi chạy module Python.

## Sync và backup

```powershell
python -m scripts.local scripts.sync_products
docker compose --env-file .env.week3 -f docker-compose.week3.yml logs --tail 30 worker
```

Worker chạy mỗi ngày **02:00 Asia/Ho_Chi_Minh**; đổi `SYNC_HOUR` và `SYNC_TIMEZONE` trong `.env.week3` rồi recreate worker nếu cần. Full sync đọc snapshot MySQL theo lô 200, upsert MongoDB theo `_id = product.id`, sau cùng mới xóa bản sao không còn ở MySQL. Chạy lại không tạo trùng. `sync_logs` lưu lịch sử từng attempt; `sync_state` chỉ cập nhật sau khi hoàn tất. Retry tối đa 3 lần, chờ 1 rồi 2 giây; MySQL advisory lock ngăn job thủ công và job lịch chạy chồng nhau.

MongoDB là bản sao tra cứu, có độ trễ đến lần sync tiếp theo; dữ liệu bị xóa ở MySQL cũng bị xóa tại đây. Muốn giữ bản backup độc lập, xuất archive riêng:

```powershell
New-Item -ItemType Directory -Force artifacts | Out-Null
docker compose --env-file .env.week3 -f docker-compose.week3.yml exec mongo mongodump --db supermarket --archive=/tmp/week3.archive.gz --gzip
docker compose --env-file .env.week3 -f docker-compose.week3.yml cp mongo:/tmp/week3.archive.gz ./artifacts/week3.archive.gz
```

Archive MongoDB không thay thế backup MySQL. Muốn dừng hệ thống mà giữ dữ liệu, dùng `docker compose --env-file .env.week3 -f docker-compose.week3.yml down` (không thêm `-v`).

## Test và benchmark

```powershell
python -m pytest -q --junitxml=artifacts/tests-local.xml
python -m scripts.run_integration --junitxml=artifacts/tests-integration.xml
python -m scripts.local scripts.benchmark --requests 100 --output artifacts/week3-benchmark
```

Bộ test đầu dùng SQLite tạm + fakeredis + mongomock. Lệnh integration yêu cầu ba service Docker đang chạy, tạo rồi xóa **database MySQL tạm do chính nó tạo**, dùng namespace Redis và database MongoDB riêng cho từng test. Không chạy các thao tác downgrade trên database ứng dụng.

Benchmark tạo Uvicorn tạm trên cổng trống và gọi HTTP loopback thật, mỗi chế độ warmup 5 request rồi đo 100 request tuần tự. Không cache / MISS / HIT được xác minh bằng header. Mỗi MISS xóa đúng cache key cần đo bên ngoài khoảng thời gian đo. Báo cáo lưu HTTP, thời gian server, truy vấn sản phẩm, EXPLAIN trước/sau composite index và cấu hình slow log. HIT vẫn đọc version trong SQL; query_ms=0 nghĩa là không chạy count/list sản phẩm, không có nghĩa là không chạm SQL. API log có response_ms, Cache HIT/MISS và query_ms. MySQL slow log nằm tại `/var/lib/mysql/slow.log`, ngưỡng 100 ms.

- [Kiến trúc và quyết định kỹ thuật](docs/WEEK3_ARCHITECTURE.md)
- [Kết quả test, benchmark và đối chiếu rubric](docs/WEEK3_TEST_REPORT.md)
- [Đọc code và bảo vệ trước mentor](docs/WEEK3_REVIEW.md)
- [Rà soát tên, Git và bản tích hợp tuần 1–3](docs/WEEK3_PRE_PUSH_REVIEW.md)

Workflow [Backend checks](.github/workflows/backend-checks.yml) chạy compile, pytest cục bộ, kiểm tra Compose và pytest với MySQL/Redis/MongoDB thật trên GitHub Actions khi push `main`, `tuan-3` hoặc mở pull request vào `main`. File cấu hình CI được sinh tạm, không dùng mật khẩu trên máy phát triển.
