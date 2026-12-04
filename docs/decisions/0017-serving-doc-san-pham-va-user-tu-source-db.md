# 0017 — Serving đọc thông tin sản phẩm và danh sách user từ source-db

- **Trạng thái**: Đã chấp nhận, **đã triển khai** 2026-12-01 (`serving/app/core/source_db_reader.py`).
  Điểm 4 dùng phiên `read_only` của psycopg, chưa tách role DB riêng.
- **Ngày**: 2026-12-01
- **Phase liên quan**: Phase 5 (serving + UI)
- **Sửa đổi**: nguyên tắc kiến trúc số 3 (`CLAUDE.md`; `bao-cao-ky-thuat.md` mục 10.1 điểm 4) — thêm ngoại lệ đọc

## Bối cảnh

Hiện tại serving nạp hai thứ trực tiếp từ Gold, không đọc source-db:

- thông tin sản phẩm (`title`, `category`, `price`, `image_url`, mô tả) từ `gold.item_features`
  (`serving/app/core/fallback.py`, `_load_once`);
- danh sách user cho UI từ `gold.user_features` (`serving/app/core/user_catalog.py`).

Lý do ban đầu là nguyên tắc 3: Iceberg là nguồn sự thật duy nhất giữa các tầng, ngoại lệ duy
nhất là `POST /interact`. Khi chuẩn bị demo (2026-12-01) lộ ba vấn đề:

1. Ở một trang TMĐT thật, tên/giá/ảnh sản phẩm lấy từ DB sản phẩm hoặc catalog service; bộ gợi ý
   chỉ trả danh sách ID. Đọc từ Gold là bản chụp theo batch, nên giá hoặc tên đổi sẽ trễ theo
   chu kỳ batch cộng chu kỳ refresh của serving.
2. Danh sách user chỉ là tiện ích demo (trang thật biết ai đang đăng nhập). Vì đọc từ Gold nên
   UI trống ("Chưa có user nào trong gold.user_features") cho tới khi pipeline build xong Gold,
   và còn trễ tới `FALLBACK_REFRESH_INTERVAL_SECONDS` (300 s mặc định; đã hạ xuống 30 s trong `.env`
   ngày 2026-12-01 để demo).
3. Serving đã phụ thuộc source-db qua `/interact` (có sẵn `psycopg[binary]` trong
   `requirements/serving.txt` và `SOURCE_DB_DSN` trong `docker-compose.yml`), nên chi phí thêm
   đường đọc là nhỏ.

## Quyết định

1. Thông tin sản phẩm đọc **chỉ đọc** từ bảng `products` của source-db, nạp định kỳ vào bộ nhớ như
   cách hiện tại (không query theo từng request).
2. Danh sách user cho UI đọc từ source-db (`users` kèm số dòng `interactions`, lấy top N theo số
   tương tác giảm dần), không còn phụ thuộc `gold.user_features`.
3. **Giữ từ Gold**: xếp hạng độ phổ biến (`num_purchases`, `num_views`) và tập ứng viên
   (active items), vì đó là số tổng hợp do pipeline tính. Model và feature vẫn qua MLflow,
   Redis và Feast. Sản phẩm mới có trong DB nhưng chưa vào Gold sẽ có thông tin hiển thị/tìm kiếm
   nhưng chưa vào tập ứng viên cho tới batch kế tiếp.
4. Đường đọc dùng kết nối chỉ đọc (role riêng) nếu cấu hình được.
5. Khi source-db tạm không sẵn sàng, giữ dữ liệu của lần nạp trước (cơ chế refresh hiện tại không
   làm sập vòng lặp).

## Lý do

- Khớp cách một hệ TMĐT thật hoạt động; thông tin sản phẩm luôn mới theo DB nguồn.
- UI không còn trống khi chưa chạy pipeline, không phụ thuộc chu kỳ refresh Gold.
- Thay đổi nhỏ (hai file, không thêm thư viện hay dịch vụ).

Đánh đổi đã cân nhắc: serving phụ thuộc thêm vào DB giao dịch cho đường đọc (tải nhỏ, theo chu
kỳ); thêm một ngoại lệ vào nguyên tắc 3, nên nguyên tắc nay có hai ngoại lệ có chủ đích.

## Hệ quả

- Khi triển khai: sửa `fallback.py` (metadata) và `user_catalog.py`; cập nhật `serving/tests`;
  build lại image `serving` gắn tag `git rev-parse --short HEAD`. `libs/` không đổi nên không
  bump version.
- Khi triển khai: sửa nguyên tắc 3 trong `CLAUDE.md` và `bao-cao-ky-thuat.md` mục 10.1/8.1,
  `docs/modules/phase-5-serving.md`, `docs/STATUS.md`. **Chưa sửa các file này lúc ghi ADR**, để
  tài liệu vẫn khớp với code hiện có.
- Ngoài repo: cập nhật kịch bản demo (cảnh 1 không còn UI trống), `PHONG-VAN-QA-BAO-VE.md` và mục
  Hạn chế của báo cáo. Video/ảnh chụp trước khi triển khai sẽ cho thấy hành vi cũ.

## Bổ sung khi triển khai (2026-12-01)

Chỉ đổi metadata + user thì trước khi chạy pipeline UI vẫn trống (trang chủ 0 sản phẩm vì độ
phổ biến từ Gold, panel lịch sử trống vì Feast chưa có `user_recent_items`). Thêm hai đường
**dự phòng**, chỉ dùng khi nguồn chính chưa có dữ liệu:

- `FallbackCatalog.popular_items()`: nếu Gold rỗng, dùng xếp hạng phổ biến tạm đếm từ
  `interactions` của source-db. Tập ứng viên cho ranker (`active_items`) vẫn chỉ từ Gold.
- `GET /users/{id}/history`: nếu Feast lỗi hoặc rỗng, đọc 10 tương tác gần nhất từ source-db
  (query theo request, chỉ đọc).

Khi Gold/Feast đã có dữ liệu, hai đường này không còn được dùng.

## Tham chiếu

- `serving/app/core/fallback.py`, `serving/app/core/user_catalog.py`, `serving/app/api/*.py`
  (gọi `state.fallback.metadata`)
- `infra/source-db/init/schema.sql`, `docker-compose.yml` (`SOURCE_DB_DSN` của `serving`)
- `docs/modules/phase-5-serving.md`
