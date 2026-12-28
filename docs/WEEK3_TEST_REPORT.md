# Báo cáo kiểm thử tuần 3

## Repository ban đầu và phạm vi thay đổi

Backend gốc có register/login/profile, Argon2, JWT access/refresh, refresh rotation một lần, logout bằng session SQLite và role đơn. Chưa có MySQL ORM cho catalog, Alembic, sản phẩm/danh mục, Redis cache, Mongo replica hoặc scheduler. Lab Docker tuần 2 là ứng dụng độc lập.

Đã bổ sung schema User–Role–Permission, refresh audit, danh mục/sản phẩm, CRUD, cache-aside EX 30, transactional version chống stale refill, daily full sync + retry/lock/log, hai revision Alembic, Compose tuần 3, seed/import/demo/benchmark và tài liệu. API auth cũ và alias `/auth` được giữ. File SQLite cũ và volume các project cũ không bị xóa. Các thay đổi chưa commit của người dùng trong main.py và ghi chép lab được giữ lại.

## Cách tái hiện

```powershell
python -m pytest -q --junitxml=artifacts/tests-local.xml
python -m scripts.run_integration --junitxml=artifacts/tests-integration.xml
python -m scripts.local scripts.benchmark --requests 100 --output artifacts/week3-benchmark-clean
```

Local dùng SQLite tạm, fakeredis, mongomock. Integration dùng MySQL 8.0, Redis 7 và MongoDB 7 thật từ Compose tuần 3. Runner tạo database MySQL ngẫu nhiên riêng, namespace Redis riêng, database MongoDB riêng, rồi dọn đúng dữ liệu tạm của lượt test. Không dùng database ứng dụng để downgrade.

Kết quả cuối, thời gian chạy và bảng benchmark được ghi ở phần **Bằng chứng lượt chạy cuối** bên dưới. File JUnit, HTTP smoke log và archive backup nằm trong `artifacts/` được gitignore; dữ liệu benchmark và log chọn lọc được lưu trong `docs/benchmarks/` để review.

## Phạm vi kiểm thử tự động

| Nhóm | Hành vi đã thực thi |
| --- | --- |
| Auth tương thích tuần 1 | Register/login, profile, alias `/auth`, refresh đồng thời chỉ một request thành công, restart app, nhiều phiên độc lập, logout bền vững |
| Auth negative | Token hết hạn, sai loại, bị sửa, session SQL hết hạn dù JWT còn hạn, user bị disable |
| Refresh audit | Có IP/user-agent/JTI/expiry, rotation và logout revoke audit, không lưu JWT gốc |
| RBAC | Thiếu token 401, user thường 403, đăng ký gửi role bị từ chối, role editor chỉ có products.create không được sửa/xóa |
| CRUD | Tạo/list/detail/PATCH/delete, 201/200/204/404, Decimal/JSON roundtrip |
| Validation | Giá âm/quá precision/quá scale, stock âm, status/slug/image URL sai, tên trống, category không tồn tại, PATCH null và payload rỗng |
| Constraint/transaction | SKU/slug trùng 409, rollback không đổi catalog version và không invalidate dữ liệu đang cache |
| Query | Pagination, lọc category/status, search và literal LIKE metacharacter, cache key phân biệt từng bộ tham số |
| Cache | MISS → HIT, TTL lúc SET là 30 giây, expiration, invalidation sau create/update/delete, stale refill vào namespace cũ không ảnh hưởng namespace mới |
| Redis lỗi | Tiêm ConnectionError: list fallback SQL, auth/login/write từ chối 503, logout revoke bằng SQL; stale Redis marker không phục hồi session |
| Mongo sync | Upsert tạo/sửa, chạy lại không trùng, hard delete và nguồn rỗng được mirror; log và watermark |
| Failure recovery | Tiêm AutoReconnect, retry ba lần, không sweep/đổi watermark khi copy thất bại, chạy lại phục hồi; mất connection giữ lock thì dừng thay vì retry không có lock |
| Concurrency sync | Giữ advisory lock bằng connection thứ nhất rồi chạy job khác, job thứ hai bị từ chối |
| Scheduler | Kiểm tra cron 02:00 Asia/Ho_Chi_Minh và thực sự chạy callback qua BackgroundScheduler không cần HTTP |
| Alembic | 0001 → 0002 → 0001 → head → base → head trên DB tạm, kiểm cột ảnh và catalog_state, alembic check không có schema drift |
| Import cũ | Nguồn SQLite không đổi byte, giữ hash/admin, chạy lại không trùng |

Các tình huống Redis mất kết nối trong pytest được tiêm exception; Mongo retry được tiêm PyMongo AutoReconnect. Integration dùng dependency thật cho các thao tác còn lại. TTL production được assert 29–30 giây ngay sau SET; test expiration rút deadline key test xuống 1 ms để tránh chờ 30 giây mỗi lượt. Test mất lock connection tiêm SQLAlchemy DBAPIError có cờ connection_invalidated; chưa thực hiện KILL connection trên MySQL server.

## HTTP thật, Redis dừng thật và backup

Đã chạy `scripts.demo` qua HTTP tới API container cổng 8013 với admin tạm có mật khẩu sinh ngẫu nhiên, không in token/password. Kết quả:

- `/ready` 200, login/profile 200, category/product 201.
- List theo category: MISS → HIT. PATCH 200, request sau MISS với dữ liệu mới.
- Trùng SKU 409. POST `/admin/sync` 200, DELETE 204, sync lại 200 để mirror thao tác xóa.
- Refresh đầu 200, dùng lại token cũ 401. Logout 200, profile sau logout 401.
- Dừng **riêng** Redis tuần 3 bằng Compose: GET products 200/FALLBACK; GET users/me 503; logout 200.
- Bật lại Redis: token đã logout vẫn 401. Redis đã được khởi động lại; các dịch vụ tuần 3 được giữ chạy.

Admin tạm do lượt smoke tạo đã được dọn trong SQL. Sản phẩm demo đã bị xóa đúng qua API; danh mục demo được giữ như script mô tả. Log HTTP không chứa credential được lưu tại `artifacts/live-smoke.log` và bản sao trong `docs/benchmarks/`.

Đã chạy mongodump database supermarket và mongorestore sang namespace tạm: **1.000 products + 3 sync_logs + 1 sync_state = 1.004 document, 0 lỗi restore**. Đếm lại products=1.000, logs=3, state=1. Database restore tạm đã được dọn; archive vẫn nằm ở `artifacts/week3.archive.gz`. Không restore đè database ứng dụng. Đây là backup MongoDB, chưa kiểm thử backup/restore MySQL hoặc PITR.

## Performance và logging

Dataset thực: 1.000 sản phẩm, chia 10 danh mục con. Request đo page=1, size=20, category có 100 sản phẩm, status=active. Mỗi chế độ warmup 5 request rồi đo 100 request, concurrency=1. HTTP/1.1 loopback tới Uvicorn tạm, urllib mở kết nối mới mỗi request; MySQL/Redis/Mongo chạy trong Docker Desktop. Database buffer pool đã warm. Các service khác trên máy vẫn chạy nên có nhiễu scheduling.

- `http_ms`: toàn bộ HTTP roundtrip và đọc body.
- `server_ms`: middleware API đến khi tạo response; không bao gồm toàn bộ truyền body.
- `query_ms`: count + page/projection + chuyển dữ liệu sang schema; không gồm version query và Redis.
- HIT query_ms=0 **không** có nghĩa là không đọc MySQL: vẫn SELECT catalog_state.version.
- MISS được ép bằng cách xóa đúng key trước request, ngoài khoảng đo. Header phải đúng BYPASS/MISS/HIT; script sẽ dừng nếu sai.

So sánh index dùng cùng query projection với baseline IGNORE INDEX và bản để optimizer tự chọn. Không DROP index thật. Kế hoạch baseline dùng PRIMARY + Using where; bản tối ưu chọn `ix_products_category_status_id` kiểu ref. Thời gian query có thể không giảm ở 1.000 hàng, vì index không phải lúc nào cũng thắng overhead ở dữ liệu nhỏ. Số `rows` EXPLAIN là ước tính, không phải số hàng đọc đo bằng EXPLAIN ANALYZE.

Đã xác nhận slow_query_log=ON, long_query_time=0.100000, file `/var/lib/mysql/slow.log` thực sự tồn tại và có dữ liệu (45.885 byte lúc kiểm tra). Không suy diễn rằng mọi query trong file là truy vấn nghiệp vụ chậm; integration cũng tạo/drop database tạm trên server này. Benchmark lưu cấu hình, plan và query timings thật. API log có HIT/MISS, query_ms và response_ms.

## Đối chiếu thang điểm mentor

| Tiêu chí | Tối đa | Bằng chứng | Mức xác minh |
| --- | ---: | --- | --- |
| CRUD MySQL hoạt động ổn định | 15 | Test thật MySQL, validation/constraint/rollback, HTTP container | Đã thực thi |
| ORM và Alembic Migration | 10 | SQLModel/SQLAlchemy; hai revision; upgrade/downgrade và check trên MySQL tạm | Đã thực thi |
| Tích hợp MongoDB, Log, Backup | 15 | Replica, sync_logs/state, dump/restore 1.004 document | Đã thực thi; chưa có MySQL PITR |
| Redis Cache | 20 | Cache-aside EX 30, key scope, invalidation/version, stale refill, Redis dừng thật | Đã thực thi |
| Daily Sync MySQL → MongoDB | 20 | Worker cron, callback scheduler chạy thật, upsert/delete/retry/lock/watermark | Đã thực thi; chưa chờ đến mốc 02:00 ngày kế tiếp |
| Hiệu năng và Logging | 10 | 300 HTTP request đo + warmup, EXPLAIN trước/sau, slow log, pooling, projection | Đã đo local; chưa load test production |
| Trình bày và giải thích kiến trúc | 10 | README, Mermaid, architecture, review và demo script | Đã viết; cần người học tự trình bày |
| **Tổng tối đa** | **100** | Đối chiếu bằng chứng, không tự khẳng định điểm mentor sẽ chấm | |

## Giới hạn và phần chưa xác minh

- Chưa đợi qua mốc 02:00 ngày kế tiếp; đã xác minh trigger, worker đang chạy và callback scheduler thực thi độc lập HTTP.
- Chưa stress test nhiều client, soak test 24 giờ, HA scheduler, public deployment, TLS hay authentication cho Redis/Mongo. Compose phục vụ local và cổng bind loopback.
- Mongo replica eventual consistency trong lúc copy; full sync O(N), chưa atomic publish snapshot hoặc incremental tombstone.
- Chưa thử process kill giữa sync/sweep, chưa KILL connection giữ advisory lock thật; đường abort mất lock được kiểm tra bằng fault injection.
- Chưa kiểm thử PITR/backup MySQL. Archive Mongo đã restore thành công nhưng không thay thế backup nguồn MySQL.
- Một cảnh báo dependency Starlette về httpx TestClient còn tồn tại; không có test bị skip hoặc nới assertion.
- `git diff --check` phát hiện một khoảng trắng cuối dòng comment main.py **đã tồn tại trong thay đổi người dùng trước khi triển khai**. Đã giữ nguyên comment đó; kiểm tra diff các file còn lại không có lỗi whitespace.

## Bàn giao và demo

Chạy lệnh setup/migration/seed trong [README](../README.md), sau đó `python -m scripts.demo --email admin@example.com`. API hiện tại ở http://localhost:8013/docs. MongoDB Compass dùng `mongodb://localhost:27028/supermarket`, không dùng cổng của project cũ. Bản bàn giao được lưu bằng commit local trên nhánh `tuan-3` theo yêu cầu tách nhánh; không push hoặc xóa volume cũ.

Đọc [WEEK3_ARCHITECTURE](WEEK3_ARCHITECTURE.md) để xem thiết kế và [WEEK3_REVIEW](WEEK3_REVIEW.md) để lần theo file, request, trade-off và câu hỏi bảo vệ. Các kiến thức cần nắm: transaction/rollback, FK/UNIQUE/CHECK, many-to-many RBAC, JWT với session và CAS refresh, cache-aside/stale refill, idempotent sync/deletion sweep, migration và cách diễn giải benchmark.

## Bằng chứng lượt chạy cuối

Ngày kiểm tra: **24/12/2026**, sau lần sửa code cuối cùng. Cùng source đã được build lại và API/MySQL/Redis/MongoDB healthy; worker có log Scheduler started. Migration trong container là `0002 (head)`.

| Lệnh | Kết quả thực tế | Thời gian |
| --- | --- | ---: |
| `python -m pytest -q --junitxml=artifacts/tests-local.xml` | **31 passed**, 0 failed, 0 skipped, exit 0 | 19,85 s |
| `python -m scripts.run_integration --junitxml=artifacts/tests-integration.xml` | **31 passed**, 0 failed, 0 skipped, exit 0 | 86,08 s |
| `python -m compileall -q ...` | Thành công, exit 0 | Không dùng làm benchmark |
| Compose runtime build/up với `--wait` | Thành công; migrate exit 0; API và ba DB healthy | Không dùng làm benchmark |
| Compose dev overlay `config --quiet` | Hợp lệ, exit 0 | Chưa khởi chạy lại dev frontend tuần 2 |
| CLI sync chạy bên trong image cuối | success, total=1.000, synced=1.000, failed=0 | 1.790 ms |

Lượt sync container cuối có job_id `aa752d7f-1cfd-449a-b7bd-9c57e273b3b4`. Mongo vẫn có 1.000 sản phẩm; sync_logs tăng theo mỗi lần chạy. Bản archive kiểm thử trước đó chứa ba log, còn database hiện tại có thêm log mới là bình thường.

Lượt benchmark được lưu bắt đầu **09:49:24 UTC**, kết thúc **09:49:41 UTC**; không chạy đồng thời test hoặc sync chủ động của task trong cửa sổ này. Các container dự án khác trên máy vẫn hoạt động. Mỗi mode 100 request, warmup 5, concurrency 1; tổng 300 request đo và 15 request warmup.

| Chế độ | HTTP mean (ms) | HTTP p50 (ms) | HTTP p95 (ms) | Server mean (ms) | Product query mean (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Không cache / BYPASS | 14,801 | 11,129 | 33,623 | 9,120 | 6,862 |
| Cache MISS | 22,963 | 19,073 | 40,484 | 16,015 | 6,297 |
| Cache HIT | 13,897 | 9,824 | 32,072 | 7,585 | 0,000 |

Cache HIT giảm thời gian server trong mẫu này, nhưng lợi ích HTTP trung bình nhỏ và có nhiễu; không kết luận về mức tăng tốc có ý nghĩa thống kê. MISS có overhead Redis và namespace nên chậm hơn bypass là kết quả thực tế, không sửa số để tạo cảm giác mọi chế độ cache đều nhanh hơn.

| Query projection theo category/status | Plan | Mean (ms) | p95 (ms) |
| --- | --- | ---: | ---: |
| Baseline IGNORE hai composite index | PRIMARY / index / Using where | 1,945 | 2,609 |
| Optimizer được dùng composite index | ix_products_category_status_id / ref / Using index condition | 2,083 | 2,837 |

Index đã được optimizer chọn nhưng **không làm query nhanh hơn ở dataset nhỏ này**. Baseline vẫn dùng PRIMARY để phục vụ ORDER BY, không phải full table scan hoàn toàn. Không suy diễn các con số trên thành benchmark trước/sau mọi tối ưu của cả ứng dụng.

Bằng chứng lưu trong repository: [results.json](benchmarks/results.json), [performance.log](benchmarks/performance.log), [HTTP smoke](benchmarks/live-smoke.log), [API không cache](benchmarks/api-no_cache.log), [API MISS](benchmarks/api-miss.log), [API HIT](benchmarks/api-hit.log). Mỗi sample JSON theo thứ tự `[http_ms, server_ms, product_query_ms, cache_status, matched_products]`.

## Bàn giao trên nhánh riêng

Nhánh `tuan-3` được tách từ `main` tại commit `b1263bd`. Toàn bộ phần triển khai database tuần 3, migration, test và tài liệu được đưa vào commit local trên nhánh này ở lần bàn giao đầu. Theo yêu cầu tích hợp sau đó, tuần 3 được rà soát bổ sung để merge vào `main`; xem [báo cáo rà soát trước push](WEEK3_PRE_PUSH_REVIEW.md).

Hai chỉnh sửa có sẵn của người dùng ở comment `main.py` và ghi chép lab tuần 2 được giữ trong working tree, không đưa vào commit tuần 3. Cấu hình và dữ liệu bí mật trong `.env`, `.env.week3`, SQLite, Docker volume và archive backup không được đưa vào Git. Các log benchmark đã kiểm tra được theo dõi tường minh để liên kết bằng chứng trong tài liệu hoạt động khi checkout sang máy khác.

Kiểm tra bàn giao gồm pytest cục bộ, pytest tích hợp với ba dịch vụ thật, compile Python, kiểm tra Compose runtime/dev, `/ready`, liên kết tài liệu và `git diff --cached --check`. Kết quả JUnit mới nhất nằm trong `artifacts/tests-local.xml` và `artifacts/tests-integration.xml`; bảng số đo benchmark bên trên được giữ là lần đo đã ghi rõ thời điểm, không tạo lại số liệu khi chỉ tách nhánh Git.

| Kiểm thử khi bàn giao nhánh | Kết quả | Thời gian chạy |
| --- | --- | ---: |
| Pytest cục bộ | 31 passed, 0 failed, 0 skipped | 38,19 s |
| Pytest tích hợp MySQL/Redis/MongoDB | 31 passed, 0 failed, 0 skipped | 94,54 s |

Cả hai lệnh exit 0. Cảnh báo Starlette/httpx đã nêu ở trên vẫn còn; không ảnh hưởng kết quả test.
