# Rà soát bản tích hợp tuần 1–3

Ngày rà soát: 28/12/2026. Phạm vi là bản backend/database tuần 3 và cách tích hợp các nhánh tuần vào `main`.

## Nhánh, tên và bố cục

| Thành phần | Quyết định |
| --- | --- |
| Repository | Giữ `mini_project_TTS`, nhất quán với URL GitHub đã dùng |
| `main` | Bản tích hợp các tuần hoàn thành; README là mục lục tuần 1–3 |
| `tuan-1`, `tuan-2`, `tuan-3` | Giữ tên ASCII đang sử dụng, không đổi tên hoặc viết lại lịch sử |
| Backend gốc | Bản mới nhất của API, tiếp tục hỗ trợ authentication tuần 1 |
| Lab tuần 2 | Giữ trong `labs/week-02/practice-fastapi/`, không đặt đè cấu hình root |
| Swagger | `Mini Project TTS - Week 3 Database API` |
| Docker Compose tuần 3 | Project `auth-week3`, file `docker-compose.week3.yml` và overlay `.dev.yml` |
| UI/AI chưa hoàn thiện | Lưu riêng tại nhánh local `wip/tuan-3-ui`, không đưa vào bản backend nộp |

Đã fetch và kiểm tra ancestry: `origin/tuan-1` và `origin/tuan-2` đều là tổ tiên của `origin/main` tại `b1263bd`. Không cần merge lại hai nhánh cũ. Tuần 3 được merge thêm theo lịch sử Git, không copy file tuần 1 đè lên backend đã nâng cấp.

## Phát hiện và sửa đổi

1. **UI đang dở:** build thực tế thất bại do thiếu `src/styles.css`; các endpoint assistant chưa được viết. Đã lưu nguyên draft và các backend endpoint phục vụ UI vào commit `d7507b4` ở `wip/tuan-3-ui`, có README ghi rõ trạng thái. Không đánh dấu UI hoàn thành.
2. **Định dạng lỗi HTTP:** handler cũ chỉ bắt FastAPI HTTPException, bỏ sót lỗi routing 404/405 từ Starlette. Đã đăng ký handler ở lớp Starlette HTTPException; giữ header `Allow` cho 405.
3. **Database lỗi:** lỗi SQLAlchemy trước đây có thể thành 500 không có thông báo API rõ ràng. Đã trả JSON 503, không trả SQL/tham số cho client và không log chuỗi exception có thể chứa dữ liệu nhạy cảm.
4. **Mật khẩu có ký tự đặc biệt:** URL kết nối của integration runner bị phân tích sai khi password chứa `@`, `/`, `#`, `?`, `%`. Đã URL-encode password và thêm test xác minh vòng khứ hồi qua SQLAlchemy URL parser.
5. **Cổng local không thống nhất:** default Redis/Mongo trong config được điều chỉnh về 16389/27028, khớp `.env.example` và Compose. Trong container vẫn dùng URL service qua environment.
6. **Mục lục repository:** README giải thích `main` là bản tích hợp, dẫn tới từng nhánh tuần và lab tuần 2.
7. **Kiểm tra trên GitHub:** thêm `.github/workflows/backend-checks.yml` cho compile, unit/integration tests, kiểm tra bốn cấu hình Compose, build/healthcheck và lưu JUnit artifact. CI dùng secret sinh tạm, không sao chép `.env.week3` của máy phát triển.

Bốn regression test mới đã được chạy **trước bản vá và đều thất bại**; sau bản vá cả bốn đều pass. Bộ test đầy đủ hiện có 35 test.

## File và dữ liệu đưa lên Git

- Theo dõi source Python, migration, test, Docker/config mẫu, tài liệu và log benchmark đã chọn.
- `.env`, `.env.week3`, SQLite, `.venv`, archive backup, JUnit phát sinh và Docker volume được giữ ngoài commit.
- Hai chỉnh sửa cá nhân đã có trước ở comment `main.py` và ghi chép lab tuần 2 được giữ ngoài commit.
- Không force-push, không xóa nhánh tuần, không xóa volume và không downgrade database ứng dụng.
- Các log benchmark trong `docs/benchmarks/` là số đo lịch sử đã ghi rõ thời điểm. Không sửa số đo khi chỉ thay đổi xử lý lỗi hoặc bố cục nhánh.

## Giới hạn còn lại

Full sync có độ trễ và MongoDB chưa publish snapshot nguyên tử; worker tắt qua mốc lịch cần chạy bù. Cache HIT vẫn đọc version SQL nên không duy trì đọc khi MySQL sập. Cấu hình hiện tại dành cho local/demo, chưa là bản triển khai public có TLS và xác thực Redis/MongoDB. Cảnh báo Starlette/httpx của TestClient vẫn còn. Các giới hạn này đã được nêu trong tài liệu kiến trúc, không bị che bởi kết quả test.

## Kết quả xác minh cuối

| Kiểm tra | Kết quả |
| --- | --- |
| Pytest cục bộ | 35 passed, 0 failed, 0 skipped; exit 0; 19,60 giây |
| Pytest tích hợp MySQL/Redis/MongoDB thật | 35 passed, 0 failed, 0 skipped; exit 0; 96,31 giây |
| Compile toàn bộ backend | Thành công |
| Compose tuần 3 runtime và dev | Hợp lệ; runtime build và healthcheck thành công |
| Compose tuần 2 dev và prod | Hợp lệ; không thay đổi source lab |
| HTTP container | `/ready` 200; `/products` 200; 404/405 đúng định dạng JSON |
| Swagger | Tên API đúng; không có endpoint UI/assistant đang dở |
| Credential và Git ignore | Không có mật khẩu local, environment thực, SQLite hoặc thư viện cài đặt trong bản nộp |
| Liên kết tài liệu và YAML workflow | Kiểm tra thành công |

JUnit được lưu local trong `artifacts/tests-local-pre-push.xml` và `artifacts/tests-integration-pre-push.xml`. Kết quả workflow chạy trên GitHub xem trong mục Actions sau khi push; không đồng nhất kiểm tra YAML local với việc CI đã chạy thành công.

Luồng tích hợp: commit phần hoàn thiện trên `tuan-3`, merge thường vào `main`, kiểm tra cây source sau merge rồi push hai nhánh. Tuần 1 và tuần 2 đã nằm trong lịch sử `main`; giữ nguyên các nhánh gốc và không force-push.
