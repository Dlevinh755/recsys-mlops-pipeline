# 0018 — Đưa ingest và transform lên trước bước kiểm tra drift

- **Trạng thái**: Đã chấp nhận, **đã triển khai và chạy thật** 2026-12-04
  (`dag_continuous_training.py`, test `tests/unit/airflow/`; kết quả ở mục "Kiểm chứng").
- **Ngày**: 2026-12-01
- **Phase liên quan**: Phase 6 (Airflow), Phase 7 (monitoring)
- **Sửa đổi**: [ADR 0014](0014-vong-lap-drift-retrain.md) mục 5 (thứ tự task của `dag_continuous_training`)

## Bối cảnh

`dag_continuous_training` hiện chạy `data_drift_report → retrain_decision → run_dag_ingest →
run_dag_transform → run_dag_features_candidates → run_dag_materialize → run_dag_training →
refresh_baseline`. Phát hiện khi chuẩn bị demo (2026-12-01):

- `data_drift_report` chỉ đọc `silver.interactions`; `retrain_decision` đếm `new_rows` cũng từ
  Silver. Silver chỉ được cập nhật bởi `dag_ingest` + `dag_transform`.
- Hai DAG đó nằm **sau** bước kiểm tra, và mọi DAG khác đều `schedule=None`. Nên dòng mới ở
  source-db không bao giờ tới Silver trước khi kiểm tra drift, trừ khi ai đó chạy tay.
- Lần chạy thật 2026-11-24 (ADR 0014) bắt đầu từ lúc Silver đã nạp sẵn `incoming/`, nên chuỗi
  ingest/transform trong DAG chạy lại trên dữ liệu đã có (không có dòng mới) và lỗ hổng không lộ.
  Lịch `@daily` thật chưa từng được kiểm chứng.

## Quyết định (đề xuất)

Đổi thứ tự thành:
`run_dag_ingest → run_dag_transform → data_drift_report → retrain_decision →
run_dag_features_candidates → run_dag_materialize → run_dag_training → refresh_baseline`.

Ingest và transform luôn chạy (tăng dần theo watermark, chạy lại không nhân đôi dữ liệu); từ
`retrain_decision` trở đi giữ nguyên cơ chế `skip_on_exit_code=99`: nếu không retrain thì
features, materialize, training, refresh_baseline bị bỏ qua và run vẫn xanh.

## Bổ sung: vòng lặp phải tự động hoàn toàn (2026-12-04)

Thiết kế yêu cầu drift → retrain chạy không cần người; chỉ lúc demo mới bấm tay. Ba chỗ làm vòng
lặp không thật sự tự động, đã sửa cùng đợt (lệch ADR 0014, nên ghi ở đây):

- DAG hết tạo ở trạng thái tạm dừng: bật sẵn với `@daily`. Trigger tay vẫn dùng như cũ.
- `retries=2`, `retry_delay` 2 phút cho DAG này (trước đó `retries=0`, một lỗi mạng thoáng qua làm hỏng
  cả vòng mà không ai chạy lại).
- `RETRAIN_COOLDOWN_HOURS` mặc định 24 → 20 (`.env.example`, `docker-compose.yml`, `Policy`): cooldown
  24 h bằng đúng chu kỳ `@daily` nên lần chạy sớm vài phút bị bỏ qua, thực tế thành 2 ngày/lần.

Vẫn cần scheduler Airflow đang chạy; chưa có Alertmanager (hạn chế cũ, không đổi).

## Lý do

- DAG tự đủ: dữ liệu mới về source-db thì chính nó đưa vào Silver rồi mới đánh giá.
- Không cần thêm lịch riêng cho `dag_ingest` / `dag_transform`.

Phương án khác đã cân nhắc: đặt lịch riêng cho `dag_ingest` và `dag_transform`, giữ nguyên
`dag_continuous_training`. Không chọn vì DAG vẫn phụ thuộc lịch bên ngoài và dễ lệch giờ.

## Hệ quả

- Ingest và transform chạy mỗi lần dù không retrain (≈ 1 phút với dữ liệu hiện tại, ước tính).
- Khi triển khai: sửa `airflow/dags/dag_continuous_training.py`, docstring và test liên quan;
  cập nhật ADR 0014 (đánh dấu mục 5 bị sửa), `docs/modules/phase-6-orchestration.md`,
  `docs/STATUS.md`; kịch bản demo bỏ bước chạy tay `dag_ingest` + `dag_transform` ở cảnh nạp dữ
  liệu mới. Chưa sửa các file đó lúc ghi ADR này, để tài liệu vẫn khớp code hiện có.
- `retrain_decision` (chính sách, cooldown, `new_rows` so với version train gần nhất) và
  `refresh_baseline` không đổi.

## Tham chiếu

`airflow/dags/dag_continuous_training.py`, `jobs/monitoring/data_drift_report.py`,
`jobs/monitoring/retrain_decision.py`, `scripts/load_incoming_batch.py` (chỉ ghi source-db).

## Kiểm chứng (2026-12-04, stack local, image airflow build lại)

- `airflow dags list-import-errors`: không lỗi; `is_paused=False`, `@daily`; `tasks list --tree` đúng
  thứ tự ADR. Unit test `tests/unit/airflow/` **chưa chạy** (image airflow không chứa thư mục `tests/`);
  thứ tự đã kiểm bằng lệnh Airflow ở trên.
- **Tự động thật:** vừa dựng lại stack, scheduler tự bắn `scheduled__2026-12-03` không ai bấm. Chuỗi
  ingest → transform → drift xanh, `retrain_decision` thoát 99 (`new rows 0/17984`), các task sau
  skipped, run xanh sau ~1 phút 40 giây (gồm ingest + transform khi không có gì mới).
- **Dòng mới vào Silver trước khi quyết định:** nạp `incoming/` vào source-db (+461 dòng), trigger tay:
  `current_rows` 17984 → 18445 ngay trong run (lỗ hổng cũ: số này sẽ không đổi). Quyết định
  `retrain=false` vì 2,6% < 20% và không drift — đúng chính sách.
- **Nhánh retrain:** hạ tạm `RETRAIN_NEW_ROWS_RATIO=0.01` (đã trả lại): `retrain=true` ("new rows 461/17984
  = 2.6% >= 1%"), features → materialize → training (3 ứng viên) → promote v3 (0,0844 > champion v2 cùng
  split 0,0776) → `refresh_baseline` dịch baseline sang v3 (18445 dòng). Run xanh.
- Chưa kiểm: lô gây drift thật (`dataset_drift=true`) qua đường mới; nhánh model bị cổng từ chối.
