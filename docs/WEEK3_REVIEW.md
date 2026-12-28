# Hiểu code và bảo vệ bài tuần 3

## Cách đọc repository

Đọc theo một request thực tế thay vì học thuộc từng hàm:

| File | Trách nhiệm | Điều cần giải thích |
| --- | --- | --- |
| `main.py` | Ghép router, lifespan, chuẩn hóa lỗi, timing, healthchecks | Startup kiểm tra schema đã migrate, không create_all |
| `config.py`, `database.py` | Cấu hình, engine, connection pool, session mỗi request | Engine dùng chung; Session không chia sẻ giữa các request |
| `models/user_models.py` | User, Role, Permission, hai bảng nối | Phân biệt role với permission; composite PK ngăn link trùng |
| `models/auth_session.py` | Phiên đang hoạt động và lịch sử refresh | Session dùng để thu hồi toàn phiên; audit giữ metadata |
| `utils/jwt_handler.py` | Tạo/kiểm JWT, CAS refresh, logout | Chữ ký và exp chưa đủ để biết phiên đã logout chưa |
| `routers/auth.py`, `routers/user.py` | Endpoint auth, current user, permission dependency | 401 khác 403; đăng ký không nhận quyền admin |
| `services/rbac.py`, `scripts/seed_admin.py` | Seed permission/role và admin có kiểm soát | Seed tường minh, chạy lại được, không nâng user thường |
| `models/catalog.py` | Product, Category, version cache | DECIMAL, JSON, FK, UNIQUE và CHECK ở DB |
| `schemas/catalog.py` | Validate input và response | Schema request khác ORM table; PATCH phân biệt absent/null |
| `routers/products.py` | HTTP CRUD và transaction | Xử lý 404/409/422, commit rồi invalidate |
| `services/catalog.py` | Truy vấn list, projection, cache-aside | Vì sao key có filter/page/version và HIT vẫn đọc SQL |
| `services/sync.py` | Full sync, lock, retry, sweep, log | Idempotency khác atomicity; không sweep khi copy lỗi |
| `scripts/worker.py` | Lịch 02:00 thực sự chạy trong process riêng | Không gắn scheduler vào mỗi Uvicorn process |
| `alembic/versions/` | Hai revision có upgrade/downgrade | Migration là lịch sử schema có version |
| `scripts/seed_data.py` | Tạo catalog demo có thể chạy lại | Không xóa dữ liệu có sẵn hoặc đổi bản ghi đang dùng |
| `scripts/import_legacy.py` | Nhập tài khoản SQLite cũ theo yêu cầu | Chỉ đọc nguồn, giữ password hash, đăng nhập lại |
| `scripts/local.py` | Đổi endpoint Docker sang localhost từ env | `mysql` là DNS trong Docker, localhost là máy đang chạy Python |
| `scripts/benchmark.py` | Đo HTTP thật và EXPLAIN | Phải nêu cỡ mẫu, warmup, tải và phần thời gian đang đo |
| `scripts/demo.py` | Demo nhiều bước qua HTTP | Không in JWT/mật khẩu ra log |
| `tests/` | Hành vi đúng, lỗi, concurrency và phục hồi | Test giả lập khác test dependency thật; xem report để phân biệt |

## Lần theo một request thêm sản phẩm

Client gửi JSON và Bearer access token. FastAPI chạy dependency lấy current user trước. JWT phải hợp lệ, Redis phải truy cập được, session MySQL phải còn hiệu lực, user active. Sau đó dependency kiểm tra `products.create` trong các permission của role.

Pydantic kiểm tra giá, stock, status, slug và loại trường lạ. Router kiểm tra category tồn tại rồi tạo ORM Product. SQL UNIQUE/FK/CHECK vẫn là lớp bảo vệ cuối cùng vì hai request có thể vượt qua kiểm tra ứng dụng cùng lúc.

Khi flush/commit, sản phẩm và catalog_state.version được ghi trong cùng transaction. Nếu trùng SKU, rollback và trả 409, không mất sản phẩm cũ hoặc đổi version. Nếu commit thành công, service mới xóa namespace cache cũ. Sau đó trả 201 và dữ liệu không chứa thông tin auth.

Câu hỏi mentor thường hỏi: “Tại sao đã check trùng ở Python vẫn cần UNIQUE?” Vì khoảng giữa SELECT và INSERT có thể có request khác INSERT cùng SKU. UNIQUE được database thực thi khi ghi; ứng dụng bắt IntegrityError, rollback, trả lỗi rõ ràng.

## Cache và race condition

Cache-aside là ứng dụng tự quyết định khi nào đọc/ghi cache. MISS không phải lỗi: đọc SQL, ghi Redis EX 30 rồi trả response. HIT trả JSON đã serialize. Redis đọc sản phẩm lỗi thì fallback SQL; xác thực lỗi thì trả 503 vì không được bỏ kiểm tra trạng thái phiên.

Không chỉ có “xóa cache sau UPDATE”. Thứ tự nguy hiểm là:

1. Reader đọc version 5 và sản phẩm cũ.
2. Writer commit sản phẩm mới và version 6, xóa key version 5.
3. Reader ghi sản phẩm cũ vào key version 5.
4. Request mới đọc version 6 nên không thể lấy key cũ.

Đó là lý do có một hàng catalog_state và version trong cache key. Test `test_stale_refill_cannot_poison_new_namespace` tái tạo thứ tự này. Trade-off là mỗi HIT vẫn có query nhỏ để biết version, và mọi writer phải tăng cùng một hàng. Không nên nói “cache loại bỏ mọi query MySQL”.

Cache key không chỉ là `/products`. Nếu thiếu page/search/category/status, request khác điều kiện sẽ dùng nhầm dữ liệu. Hiện response là public và cùng phạm vi cho mọi user; nếu sau này lọc theo quyền phải thêm scope vào key.

## JWT, session và refresh rotation

JWT có chữ ký giúp server kiểm tra token có bị sửa và đã hết hạn chưa. Token có thể còn exp nhưng user đã logout. Vì vậy `sid` liên kết JWT với session MySQL; xóa session khiến mọi access/refresh của phiên bị từ chối.

Refresh token có jti ngẫu nhiên. SQL chỉ đổi `refresh_jti` khi giá trị cũ khớp, user/sid khớp và chưa hết hạn. Hai request dùng cùng token không thể cùng thắng conditional UPDATE. Audit cũ revoked và audit mới được ghi cùng transaction. Không dùng read → kiểm tra Python → write tách rời vì dễ race.

Redis lưu marker user_id và TTL, không lưu nguyên JWT. SQL vẫn quyết định phiên còn hợp lệ để marker stale không vô tình khôi phục phiên đã logout. Quyền cũng đọc từ DB nên không nhét toàn bộ role vào JWT rồi tin trong bảy ngày.

JTI không phải bí mật thay thế token. Người biết JTI vẫn không thể dùng nó để đăng nhập. Password được Argon2 hash; importer giữ hash cũ, không cần và không thể khôi phục mật khẩu để chuyển dữ liệu.

## Đồng bộ ba loại thay đổi

Thêm mới: Mongo chưa có `_id` thì upsert tạo document. Sửa: cùng `_id` bị replace bằng trạng thái snapshot mới. Xóa: sau khi copy xong, document không mang job_id hiện tại bị sweep. Nếu SQL rỗng, sweep làm Mongo products rỗng.

Chỉ đọc `updated_at > last_sync` sẽ không thấy hard delete vì hàng đã biến mất. Full sync giải quyết việc này đơn giản với dữ liệu nhỏ. Đổi lại chi phí O(N) mỗi ngày. Incremental muốn đúng phải có tombstone/deletion log và xử lý biên timestamp; chưa cần cho bài này.

Idempotency nghĩa là chạy lại không sinh bản sao trùng nhờ `_id` ổn định. Nó không có nghĩa là toàn bộ Mongo được cập nhật nguyên tử. Người đọc Mongo có thể thấy một phần dữ liệu cũ và mới trong lúc job chạy; ứng dụng nghiệp vụ vẫn lấy MySQL làm nguồn chính.

Job có MySQL advisory lock để scheduler và HTTP không chạy chồng. GET_LOCK giữ trên connection và không hết lease sau một khoảng tùy ý. Retry chỉ tối đa ba lần. Nếu copy lỗi không được sweep hoặc đổi watermark. Nếu Mongo tắt hoàn toàn, ghi log vào chính Mongo là bất khả thi, nên còn log stderr của worker.

## ORM, migration và truy vấn

SQLModel là lớp ORM dựa trên SQLAlchemy, vẫn dùng SQLAlchemy Engine/Session/query/transaction. Pydantic kiểm tra dữ liệu API; ORM model ánh xạ bảng; Alembic quản lý lịch sử schema. Ba vai trò này bổ sung nhau.

`0001` tạo bảng, `0002` thêm image_url bằng ALTER. `upgrade head` áp dụng revision chưa chạy. `downgrade 0001` bỏ cột ảnh, nên không làm trên database đang có dữ liệu cần giữ. Test phải dùng DB riêng. `create_all` không mô tả được lịch sử ALTER/downgrade nên không thay Alembic.

Composite index `(category_id,status,id)` phù hợp `WHERE category_id=? AND status=? ORDER BY id`. Thứ tự cột ảnh hưởng khả năng dùng index. `EXPLAIN` cho biết kế hoạch ước tính, không phải thời gian đo thực tế. `rows` trong EXPLAIN là ước tính, không được trình bày như số hàng đã đọc chính xác.

Danh sách trả tối đa 100 hàng, chỉ chọn các cột response và không đọc relationship category cho từng sản phẩm. Nếu mỗi hàng lại truy vấn category riêng, sẽ thành N+1. Với user list, selectin eager loading lấy role/permission theo tập ID, tránh số query tăng tuyến tính theo số user.

Pool giúp tái sử dụng kết nối nhưng mỗi request vẫn có Session riêng. Tăng worker làm tăng tổng pool; phải tính theo giới hạn MySQL. Không dùng một global Session cho nhiều request/thread.

## Đọc benchmark đúng

Phải phân biệt HTTP roundtrip, thời gian xử lý server và thời gian truy vấn sản phẩm. X-Query-Ms đo count/page/projection/validation; HIT là 0 ở phần này nhưng vẫn đọc catalog version. HTTP còn có mở kết nối loopback, ASGI, JSON và scheduling của hệ điều hành.

So sánh trước/sau index trong benchmark dùng IGNORE INDEX để có baseline trên cùng dữ liệu, không xóa index thật. Dataset chỉ 1.000 sản phẩm, concurrency 1, DB đã warm. Index có thể dùng đúng nhưng không nhanh hơn trong mẫu nhỏ; hãy giải thích bằng số đo, không ép kết luận “thêm index luôn nhanh”.

Để bảo vệ: mở kết quả JSON, chỉ ra cỡ mẫu/warmup, p50/p95, header chứng minh MISS/HIT và kế hoạch EXPLAIN. Nêu rõ máy đang chạy nhiều container và chưa có load test production.

## Kịch bản trình bày 8–10 phút

1. Nêu MySQL là nguồn chính, Redis tăng tốc đọc và quản lý marker phiên, Mongo là bản sao theo lịch.
2. Mở Mermaid và giải thích User–Role–Permission, DECIMAL, JSON, các FK/UNIQUE.
3. Chạy `python -m scripts.demo` để xem CRUD, cache, sync, refresh, logout.
4. Mở Compass đúng `mongodb://localhost:27028/supermarket`, xem `_id`, `_sync_job`, sync_logs và watermark.
5. Mở `scripts/worker.py`, log “Scheduler started” và test scheduler không phụ thuộc HTTP. Lịch thực tế là 02:00 giờ Việt Nam.
6. Mở hai revision, rồi kết quả test migration trên DB tạm. Không demo downgrade trên DB ứng dụng.
7. Trình bày benchmark và giải thích một trade-off: thêm lượt đọc version để xử lý stale refill.
8. Kết thúc bằng giới hạn: eventual consistency, full sync cho dữ liệu nhỏ, cấu hình phục vụ local, cần backup độc lập.

## Tự kiểm tra kiến thức

- Vì sao project mới vẫn nhìn thấy database cũ khi nối cùng MongoDB server? Dữ liệu thuộc server/volume, không thuộc thư mục code.
- Vì sao logout không chỉ xóa JWT ở client? Token bị sao chép vẫn có thể được gửi tiếp; server cần thu hồi session.
- Vì sao không cho user gửi role khi register? Đó là quyền do hệ thống quản trị cấp, không phải dữ liệu profile.
- Commit thất bại có xóa cache không? Không; version và mutation rollback cùng nhau.
- Nếu Redis lỗi đúng lúc invalidation? Version SQL mới khiến request sau không đọc namespace cũ.
- Nếu sync lỗi ở sản phẩm thứ 50? Không sweep; watermark thành công cũ giữ nguyên; retry lại bằng upsert.
- Nếu worker chạy hai bản? MySQL lock chỉ cho một sync cùng lúc; lịch dư có thể bị skip.
- Replica có thay thế backup không? Không; xóa nguồn sẽ được sync sang replica, cần archive riêng để khôi phục lịch sử.
