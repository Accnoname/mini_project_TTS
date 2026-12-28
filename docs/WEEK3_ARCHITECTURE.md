# Kiến trúc tuần 3

## Phạm vi nâng cấp

Trước khi nâng cấp, backend gốc dùng FastAPI, SQLModel/SQLAlchemy và SQLite; có Argon2, JWT access/refresh, refresh rotation bằng conditional UPDATE, session SQL bền vững và trường role đơn. Chưa có sản phẩm, Alembic, cache, Mongo sync hoặc worker. Lab Docker tuần 2 là ứng dụng riêng, không dùng code auth gốc.

Giữ SQLModel để tái sử dụng ORM SQLAlchemy đã có, thêm PyMySQL cho MySQL. Không cần chuyển toàn bộ sang một ORM khác. Code mới nằm ở backend gốc; cấu hình Compose tuần 3 và volume có tên riêng. Hai thay đổi chưa commit của người dùng ở main.py và ghi chép lab được giữ lại. Không push hoặc xóa volume.

```mermaid
flowchart LR
    Client[Swagger / HTTP client] --> API[FastAPI]
    API --> Auth[JWT + RBAC]
    Auth --> SQL[(MySQL: users / roles / sessions)]
    Auth --> Redis[(Redis: session TTL)]
    API --> Catalog[Catalog service]
    Catalog --> SQL
    Catalog --> Redis
    Worker[APScheduler: mỗi ngày 02:00] --> Sync[Full sync + MySQL advisory lock]
    API -->|permission sync.run| Sync
    Sync -->|snapshot + keyset batches| SQL
    Sync -->|upsert rồi sweep| Mongo[(MongoDB: products / sync_logs / sync_state)]
    Migrate[Alembic migrate service] --> SQL
```

## Schema và quan hệ

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned
    roles ||--o{ role_permission : grants
    permissions ||--o{ role_permission : defines
    users ||--o{ auth_sessions : opens
    users ||--o{ refresh_tokens : audits
    categories o|--o{ categories : parent
    categories ||--o{ products : contains
    users {
        int id PK
        string username UK
        string email UK
        string password_hash
        string full_name
        bool is_active
        datetime created_at
        datetime updated_at
    }
    roles {
        int id PK
        string name UK
        string description
        datetime created_at
        datetime updated_at
    }
    permissions {
        int id PK
        string name
        string code UK
        string description
        datetime created_at
        datetime updated_at
    }
    user_roles {
        int user_id PK,FK
        int role_id PK,FK
    }
    role_permission {
        int role_id PK,FK
        int permission_id PK,FK
    }
    auth_sessions {
        string id PK
        int user_id FK
        string refresh_jti
        datetime expired_at
    }
    refresh_tokens {
        int id PK
        int user_id FK
        string session_id
        string jti UK
        bool revoked
        string ip_address
        string user_agent
        datetime created_at
        datetime expired_at
    }
    categories {
        int id PK
        string name
        string slug UK
        int parent_id FK
        string description
        datetime created_at
        datetime updated_at
    }
    products {
        int id PK
        string sku UK
        string slug UK
        string name
        string description
        decimal price
        decimal cost_price
        int category_id FK
        int stock
        json attributes
        string image_url
        enum status
        datetime created_at
        datetime updated_at
    }
    catalog_state {
        int id PK
        int version
    }
```

Đề mô tả `user_roles` trùng `roles`; quyết định dùng bảng nối với composite PK `(user_id, role_id)`. Một user có nhiều role, một role có nhiều permission. `role_permission` cũng có composite PK. Mọi khóa ngoại số đều là INTEGER có cùng signedness với khóa chính. User/role/permission link dùng CASCADE; product/category và category cha dùng RESTRICT để tránh xóa dây chuyền sản phẩm.

`refresh_tokens.session_id` cố ý không có FK tới auth_sessions: khi logout xóa phiên, metadata audit vẫn còn. Nó được truy vấn bằng composite index `(session_id, revoked)`. JTI là định danh ngẫu nhiên, không phải JWT có thể dùng đăng nhập. Không lưu JWT hoặc mật khẩu gốc trong SQL/Redis. Redis lưu `auth:session:<sid> → user_id` với TTL còn lại của phiên.

Tiền dùng DECIMAL(12,2) và Python Decimal. JSON trả tiền dưới dạng chuỗi chính xác; Mongo bản sao cũng dùng chuỗi thập phân. Stock và tiền có CHECK constraint ngoài validation Pydantic. Trạng thái là ENUM active/inactive/archived. Thời gian SQL là UTC DATETIME; đổi sang giờ Việt Nam khi trình bày nếu cần, lịch worker có timezone rõ ràng.

## Authentication và phân quyền

1. Register chỉ chấp nhận email/password/username/full_name, gắn role user đã seed. Trường role lạ trả 422. Nếu thiếu seed trả 503.
2. Login kiểm tra Argon2 và is_active. SQL ghi session + refresh metadata trong cùng commit, Redis ghi session marker có TTL, trả access 30 phút và refresh 7 ngày. Không tin header X-Forwarded-For từ client cho metadata IP.
3. Mỗi request bảo vệ kiểm tra chữ ký, exp, type, sub, sid, jti; truy cập Redis phải thành công. Sau đó kiểm tra phiên MySQL còn tồn tại/chưa hết hạn và user còn active. Role/permission được lấy từ SQL theo request.
4. Refresh dùng conditional UPDATE trên `(sid, user_id, refresh_jti, expired_at)` và thu hồi audit row cũ trong cùng transaction. Hai request đồng thời chỉ một request thắng; request thua rollback và nhận 401.
5. Logout xóa session và revoke mọi refresh audit row cùng sid rồi commit. Xóa Redis sau đó. SQL vẫn chặn token kể cả Redis còn marker cũ. Những phiên khác của user không bị thu hồi.

Redis lỗi ở bước xác thực trả 503, không bỏ qua kiểm tra session/quyền. Logout vẫn có thể revoke trong SQL khi Redis lỗi. Nếu SQL commit login/refresh thành công nhưng ghi Redis thất bại, client nhận 503 và có thể đăng nhập lại; chấp nhận một phiên/audit chưa được client dùng để giữ giải pháp đơn giản.

Trade-off: cache session không loại bỏ lượt đọc SQL. Đổi lại, logout/disable/revoke permission có hiệu lực qua SQL ngay cả khi cache bị stale; không cần distributed transaction. Access token cũ vẫn hợp lệ sau refresh trong cùng phiên cho tới exp hoặc logout. Chưa áp dụng replay detection thu hồi toàn bộ token family vì có thể gây mất phiên khi client refresh song song; refresh cũ bị từ chối là yêu cầu bắt buộc đã đáp ứng.

## Cache-aside và tính nhất quán

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant S as MySQL
    participant R as Redis
    C->>A: GET /products?page=...&filter=...
    A->>S: đọc catalog_state.version
    A->>R: GET products:v{version}:{hash(params)}
    alt HIT
        R-->>A: JSON ProductPage
    else MISS hoặc Redis lỗi
        A->>S: count + projection + pagination
        S-->>A: kết quả
        A->>R: SET JSON EX 30 (best effort)
    end
    A-->>C: response + X-Cache + timing
    C->>A: POST / PATCH / DELETE
    A->>S: thay đổi sản phẩm + tăng version, cùng transaction
    S-->>A: COMMIT thành công
    A->>R: xóa namespace version cũ (best effort)
    A-->>C: thành công
```

Cache key phân biệt page, size, category_id, search và status bằng JSON sort keys + SHA-256. Danh sách public hiện giống nhau cho mọi user nên không cần user ID trong key. Nếu sau này ẩn cost_price hoặc inactive theo quyền, phải bổ sung scope hoặc tách schema/key.

TTL luôn EX 30. JSON lỗi trong cache được coi như MISS. Redis GET/SET lỗi thì đọc SQL, ghi log FALLBACK. Chỉ xóa cache sau commit; rollback không tăng version và không invalidate.

Vấn đề race: reader đọc dữ liệu cũ, writer commit và xóa cache, reader mới SET kết quả cũ. Version SQL trong cùng transaction giải quyết: reader chỉ ghi vào namespace cũ; request sau commit lấy version mới. Redis invalidation thất bại cũng không phục hồi namespace cũ. Các key cũ tự hết hạn sau 30 giây. Đổi lại HIT vẫn có một SELECT nhỏ; catalog_state là điểm tuần tự hóa các thao tác ghi, phù hợp mini project, có thể thành bottleneck nếu tốc độ ghi lớn.

## Daily sync

Chọn **full sync** vì catalog nhỏ và cần xử lý cả hard delete mà không thêm tombstone/CDC. Snapshot MySQL dùng REPEATABLE READ, đọc count rồi keyset `id > last_id LIMIT 200`. Cùng snapshot giúp không bỏ sót/thêm sai do pagination khi dữ liệu nguồn thay đổi giữa các lô. Memory giới hạn theo lô; SQLModel session expunge sau mỗi lô.

Mỗi job có UUID. Upsert Mongo `replace_one({_id: product.id}, document, upsert=True)`, gắn `_sync_job` và synced_at. Sau khi mọi bản ghi đã copy thành công, xóa document có `_sync_job` khác. Nếu SQL rỗng, sweep xóa toàn bộ products replica. Không sweep khi copy thất bại. Sau sweep mới ghi log success và watermark. Một attempt thất bại không đổi watermark thành công trước đó.

MySQL GET_LOCK trên một connection riêng cho nguồn sync được giữ suốt job, kể cả retry; đọc snapshot dùng chính connection giữ lock. Không dùng lease TTL vì job dài có thể vượt lease rồi chạy chồng. Giải phóng lock trong finally; mất connection nguồn làm các lượt đọc tiếp theo thất bại. Trong test SQLite, lock chỉ có hiệu lực trong một process; môi trường chạy thật dùng MySQL. CLI, HTTP và scheduler dùng chung service/lock.

Mỗi attempt có một log: job_id, started_at, finished_at, status, total_records, synced_records, failed_records, duration_ms, error_message. failed_records là số bản ghi chưa copy thành công; lỗi ở giai đoạn sweep có thể có failed_records=0 nhưng status=failed. Retry lỗi SQL/PyMongo tối đa ba attempt; lỗi code không bị retry vô hạn. Riêng mất connection giữ advisory lock thì dừng invocation, không tự reconnect rồi tiếp tục khi lock đã mất; lần chạy mới phải lấy lock lại. Nếu MongoDB hoàn toàn mất kết nối, không thể ghi sync_logs, nên stderr của worker là bằng chứng lỗi. Process bị kill có thể để lại log running; lần chạy sau làm lại full sync và không tạo trùng.

Trade-off: Mongo đọc có thể thấy dữ liệu đang chuyển dần giữa hai snapshot; đây là eventual consistency, chưa phải atomic snapshot publish. Full sync O(N), mỗi bản ghi một upsert để dễ kiểm tra và retry; nếu dữ liệu lớn mới cân nhắc bulk writes, incremental + tombstone. Bản replica bị xóa theo SQL, nên backup lịch sử cần archive riêng.

## Performance, vận hành và giới hạn

- Unique indexes cho username/email/SKU/slug/JTI; composite index `(category_id,status,id)` cho lọc nhóm + trạng thái và sort ID, `(status,id)` cho lọc trạng thái độc lập. Không thêm index B-tree cho `%search%` vì truy vấn này không tận dụng được prefix.
- Danh sách sản phẩm projection theo schema, hai query count/page cố định, không lazy-load category. User roles/permissions dùng selectin eager loading để tránh N+1. Pagination size ≤100; OFFSET sâu vẫn tốn chi phí, keyset dành riêng cho sync.
- MySQL connection pooling size=10, overflow=10 mỗi process, pre_ping và recycle=1800s. Giới hạn kết nối tổng tăng khi tăng process/replica. Sync giữ một connection cho snapshot và advisory lock.
- API log method/path/status/response_ms; cache HIT/MISS; product query_ms. Không log password, JWT, Authorization hoặc URL chứa credential. SQL slow log bật ở 100 ms, nằm trong MySQL volume.
- Benchmark so sánh raw query với IGNORE INDEX và kế hoạch tự chọn index trên cùng dữ liệu; không DROP index của database đang dùng. Nếu index không làm nhanh hơn trên 1.000 dòng, báo đúng kết quả đó.
- Compose có MySQL, MongoDB, Redis persistent volume, healthchecks, migration one-shot, API và scheduler độc lập. Cổng bind loopback, Docker network dùng DNS service. Môi trường này phục vụ học/demo local, chưa cấu hình TLS, Redis/Mongo authentication hoặc public deployment.
- Scheduler phải được chạy liên tục để đến lịch; downtime qua 02:00 cần chạy CLI bù. Chưa có HA scheduler, rate limit login, quy trình PITR hay load test production. Redis key hết hạn tự dọn; audit SQL cần retention job nếu dùng lâu dài.

## Nguồn tham chiếu

Quy tắc transaction và session dựa trên [SQLAlchemy Session Basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html). Cách tổ chức revision và upgrade/downgrade tham khảo [Alembic Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html). Các lựa chọn version cache và full sync ở trên là quyết định triển khai của dự án, được kiểm chứng bằng test, không phải cam kết về hiệu năng production.
