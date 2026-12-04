# 0019 — Public UI qua Cloudflare Tunnel (chạy trong Docker, khởi động cùng stack)

- **Trạng thái**: Đã chấp nhận (bản đầu dùng profile `tunnel`, đã đổi sang chạy mặc định cùng stack 2026-12-04), **đã chạy thật 2026-12-04** (mục "Kiểm chứng") (cần token và hostname của chủ project)
- **Ngày**: 2026-12-04
- **Phase liên quan**: Phase 5 (UI), hạ tầng
- **Sửa đổi**: câu "chạy hoàn toàn local" của `CLAUDE.md`/báo cáo: hệ thống vẫn chạy local, chỉ UI có thêm một URL công khai

## Bối cảnh

Cần cho người ngoài (giảng viên, hội đồng) xem UI demo từ xa mà không mở cổng router và không
dựng cloud. Cloudflare Tunnel cho phép máy local chủ động kết nối ra ngoài, nên không có cổng nào
mở vào.

## Quyết định

1. Thêm service `cloudflared` vào `docker-compose.override.yml` (không vào `docker-compose.yml`,
   theo `CLAUDE.md` "Không làm"). **Khởi động cùng stack** (không dùng profile) theo yêu cầu của
   chủ project. Hệ quả: máy chưa có token (clone mới, CI) thấy container `cloudflared` lỗi rồi
   Docker khởi động lại liên tục có backoff; không service nào phụ thuộc nó nên vô hại.
   Tắt hẳn: `docker compose stop cloudflared`.
   **CI không chạy nó:** `docker-compose.ci.yml` gán `cloudflared` vào profile `ci-disabled`
   (Jenkins gộp cả file override, không có token và không nên kéo image này); đã kiểm tra bằng
   `docker compose -f docker-compose.yml -f docker-compose.override.yml -f docker-compose.ci.yml config --services`.
2. Token trong `.env` (`CLOUDFLARE_TUNNEL_TOKEN`), truyền vào container bằng biến `TUNNEL_TOKEN`
   thay vì `--token` ở command line, để token không lộ trong `docker ps`/`docker inspect`.
   `.env.example` chỉ có dòng rỗng. `.gitignore` thêm `.env.*` (trừ `.env.example`) vì có các file
   sao lưu `.env.bak-*`.
3. Tunnel kiểu **remotely-managed**: ánh xạ hostname → origin cấu hình trong Cloudflare dashboard
   (Public Hostname, service `http://ui:8501`, tên service Compose trên cùng mạng `reco-net`).
   Chỉ **UI** được public; `serving` (8000), Airflow, MLflow, MinIO, Grafana không có route.
4. Image mặc định `cloudflare/cloudflared:latest` (theo yêu cầu); ghim phiên bản qua `CLOUDFLARED_IMAGE`.
   Khác với các image khác của dự án đều ghim phiên bản.

## Rủi ro cần nói rõ

- **UI công khai không có xác thực.** Nút "Đã mua" gọi `POST /interact`, ghi vào Redis và source-db
  của stack: người ngoài làm đổi dữ liệu và gợi ý thật. Với bản demo nên bật **Cloudflare Access**
  (đăng nhập email/OTP) trên hostname, hoặc chỉ mở tunnel trong lúc demo (`docker compose stop cloudflared`).
- Mỗi lần bấm sẽ sinh thêm tương tác, làm lệch "không có dữ liệu mới" của kịch bản demo drift;
  tắt tunnel trước khi diễn tập hoặc quay video.
- Khi tunnel chạy, UI phụ thuộc kết nối Internet của máy local và dịch vụ Cloudflare.
- Token là bí mật: nếu lộ, tạo lại ở dashboard. Không dán token vào chat, README hay commit.

## Kiểm chứng (2026-12-04)

- Container `cloudflared` (phiên bản 2026.5.0, giao thức QUIC) lên cùng stack; log báo **4 kết nối đã
  đăng ký** và cấu hình ingress nhận từ dashboard: một hostname → `http://ui:8501`, mọi đường khác
  `http_status:404`. Token trong log bị che (`TUNNEL_TOKEN:*****`).
- Từ Internet (máy chạy stack gọi ra qua hostname công khai): `GET /` và `/_stcore/health` trả **200**,
  trang là `<title>Streamlit</title>`.
- Serving không lộ ra: `/docs` trên hostname công khai trả trang của Streamlit (không có Swagger), vì
  Streamlit trả shell của UI cho mọi đường dẫn lạ; ingress chỉ trỏ tới `ui`.
- **Chưa bật Cloudflare Access**: `GET /` trả 200 ngay, không chuyển hướng đăng nhập, nghĩa là UI đang
  công khai không xác thực (rủi ro ở trên vẫn còn).
- Log có cảnh báo `failed to sufficiently increase receive buffer size` của thư viện QUIC trên Docker
  Desktop/WSL: chỉ ảnh hưởng hiệu năng, tunnel vẫn hoạt động.
- Chưa kiểm: websocket của Streamlit qua tunnel (bấm "Đã mua" từ trình duyệt ngoài mạng), và chạy lại
  sau khi `docker compose down` rồi `up`.
