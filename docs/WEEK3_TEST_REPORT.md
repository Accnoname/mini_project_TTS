# Kiểm thử và benchmark tuần 3

## Kiểm thử

Lần xác minh trước khi dọn tài liệu ghi nhận **35/35 test cục bộ** và **35/35 test tích hợp**. Lượt cục bộ dùng SQLite tạm, fakeredis và mongomock. Lượt tích hợp dùng MySQL, Redis và MongoDB từ Docker Compose với dữ liệu riêng cho bộ test. Xem cách chạy lại trong [README](../README.md).

| Phạm vi | Kịch bản đã kiểm thử |
| --- | --- |
| Authentication và RBAC | Refresh đồng thời, thu hồi phiên, token hết hạn, user bị khóa, quyền `401` và `403`. |
| Catalog và Redis | CRUD, phân trang, dữ liệu không hợp lệ, SKU trùng, TTL 30 giây, invalidation và request ghi lại cache cũ. |
| Đồng bộ MongoDB | Thêm, sửa, xóa, chạy lại không trùng, lỗi giữa chừng, retry và khóa chống chạy chồng. |
| Worker và Alembic | Kiểm tra lịch 02:00 giờ Việt Nam, chạy callback qua scheduler và kiểm tra upgrade/downgrade trên database tạm. |
| Xử lý lỗi API | `404`/`405` đúng định dạng JSON. Lỗi database trả `503` với thông báo chung. |

Lượt demo qua HTTP còn kiểm tra Redis dừng thật. API đọc sản phẩm chuyển sang MySQL, API cần xác thực trả `503`, và logout vẫn thu hồi phiên. Bản dump MongoDB được restore sang database tạm với **1.004 document, 0 lỗi**, gồm 1.000 sản phẩm, 3 log đồng bộ và 1 bản ghi trạng thái.

## Benchmark

Lượt đo local ngày 24/12/2026 dùng 1.000 sản phẩm. Mỗi chế độ chạy 5 request warmup rồi đo 100 request tuần tự tới cùng truy vấn lọc theo danh mục và trạng thái, với `page=1`, `size=20`.

| Chế độ | HTTP trung bình | HTTP p95 | Xử lý tại API trung bình |
| --- | ---: | ---: | ---: |
| Không dùng cache | 14,801 ms | 33,623 ms | 9,120 ms |
| Cache MISS | 22,963 ms | 40,484 ms | 16,015 ms |
| Cache HIT | 13,897 ms | 32,072 ms | 7,585 ms |

Cache HIT vẫn đọc `catalog_state.version` trong MySQL. `EXPLAIN` cho thấy MySQL chọn index `(category_id, status, id)` cho truy vấn mẫu. Thời gian truy vấn trung bình là 1,945 ms khi bỏ hai composite index bằng `IGNORE INDEX` và 2,083 ms khi để optimizer tự chọn. Kết quả này chỉ phản ánh dữ liệu và tải của lượt đo local.

Script benchmark lưu mẫu đo, kế hoạch `EXPLAIN` và log API vào `artifacts/week3-benchmark/` khi chạy theo README.

## Giới hạn xác minh

Lịch cron và khả năng chạy độc lập với HTTP đã được kiểm tra qua scheduler. Chưa theo dõi qua mốc 02:00 của ngày kế tiếp hoặc chạy load test ở môi trường production. Kiểm tra lỗi retry MongoDB và mất kết nối giữ khóa sync dùng mô phỏng lỗi có kiểm soát.
