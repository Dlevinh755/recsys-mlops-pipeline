# Trạng thái triển khai

> Cập nhật mỗi khi một phase chuyển trạng thái. Xem quy ước cập nhật trong
> `CLAUDE.md` mục "Quy ước bắt buộc khi hoàn thành một phase".

Cập nhật lần cuối: 2026-12-01 (serving đọc sản phẩm + user từ source-db — ADR 0017; trước đó 2026-11-26: thử clone sạch, ba ứng viên mặc định — ADR 0016; cổng promote, vòng lặp drift → retrain — ADR 0013–0015; Jenkins build #13 — ADR 0011)

| Phase | Nội dung | Trạng thái | Tài liệu as-built |
|---|---|---|---|
| 0 | Khung project & hạ tầng nền tảng | ✅ Hoàn thành | [phase-0-ha-tang-nen.md](modules/phase-0-ha-tang-nen.md) |
| 1 | Extract & cơ chế watermark | ✅ Hoàn thành | [phase-1-extract-watermark.md](modules/phase-1-extract-watermark.md) |
| 2 | Lakehouse Bronze → Silver → Gold (Iceberg) | ✅ Hoàn thành | [phase-2-lakehouse.md](modules/phase-2-lakehouse.md) |
| 3 | Feature Store (Feast + Redis) — thiết kế theo hướng chuỗi (ADR 0004) | ✅ Hoàn thành | [phase-3-feature-store.md](modules/phase-3-feature-store.md) |
| 4 | Training & Model Registry — **GRU4Rec, không phải LightGBM** (ADR 0004) | ✅ Hoàn thành | [phase-4-training.md](modules/phase-4-training.md) |
| 5 | Serving (FastAPI) + UI (Streamlit) | ✅ Hoàn thành | [phase-5-serving.md](modules/phase-5-serving.md) |
| 6 | Orchestration (Airflow) | ✅ Hoàn thành | [phase-6-orchestration.md](modules/phase-6-orchestration.md) |
| 7 | Monitoring (Prometheus/Grafana + Evidently) | ✅ Hoàn thành | [phase-7-monitoring.md](modules/phase-7-monitoring.md) |
| 8 | CI/CD, test, tài liệu, đóng gói `libs/` | ✅ Hoàn thành | [phase-8-cicd.md](modules/phase-8-cicd.md) |
| 9 | ~~Sequence Model (mở rộng, tùy chọn)~~ — gộp vào Phase 4 theo ADR 0004 | ⬜ N/A | — |
| 10 | AGF-GRU4Rec thay GRU4Rec chỉ-ID + cột `category_path` (ADR 0008) | ✅ Đã chạy thật end-to-end (2026-11-19) và qua Jenkins (build #13): 49 unit + 5 model smoke test pass; cổng promote cùng split, vòng drift → retrain, đa ứng viên (ADR 0013–0015); 8 dòng fixture: đã rõ nguyên nhân (7.3) | [phase-10-agf.md](modules/phase-10-agf.md) |

## Trạng thái tổng thể

**2026-12-04 — Public UI qua Cloudflare Tunnel (ADR 0019):** service `cloudflared` chạy cùng stack
(`docker-compose.override.yml`; CI tắt bằng profile `ci-disabled`), token trong `.env`. Đã kiểm: 4 kết nối
tunnel, hostname công khai trả UI Streamlit (200), serving không lộ ra. **Chưa bật Cloudflare Access**
nên UI công khai không xác thực và nút "Đã mua" ghi vào dữ liệu thật; tắt tunnel khi diễn tập demo drift
(`docker compose stop cloudflared`). Chưa kiểm websocket từ trình duyệt ngoài mạng.

**2026-12-04 — ADR 0018 đã triển khai và chạy thật:** `dag_continuous_training` chạy ingest →
transform trước `data_drift_report`/`retrain_decision`; DAG bật sẵn `@daily`, `retries=2`;
`RETRAIN_COOLDOWN_HOURS` mặc định 24 → 20. Thêm `tests/unit/airflow/` (cần image airflow). Đã kiểm trên stack: scheduler tự bắn một run `scheduled__` (retrain=false), lô
`incoming/` vào Silver trước khi quyết định, nhánh retrain → promote v3 (chi tiết ADR 0018). Test
`tests/unit/airflow/` chưa chạy trong image. Kịch bản demo `side_doc/` chưa sửa.

**2026-12-01 — Serving đọc sản phẩm và user từ source-db (ADR 0017):** thông tin
hiển thị sản phẩm và danh sách user cho UI đọc read-only từ source-db; độ phổ biến
và tập ứng viên vẫn từ Gold. UI có user và tìm kiếm được ngay cả trước khi chạy
pipeline. 46 test `serving/tests` pass, chạy lại 2026-12-04 (bỏ qua `test_model_reload.py` cần stack
thật). Chưa cập nhật kịch bản demo / tài liệu ngoài repo.

**2026-11-26 — Thử clone sạch và ba ứng viên mặc định (ADR 0016):** `git clone` vào thư mục
mới trên Windows, dựng lại toàn bộ pipeline và chạy đủ 5 DAG (ingest 32 s, transform 35 s,
features 22–33 s, materialize 46–54 s, training 405–475 s với 3 ứng viên), nạp `incoming/` và
`dag_monitoring` cho báo cáo drift thật. Lộ các lỗ hổng đã sửa trong repo/tài liệu: thiếu
`.gitattributes` (script `.sh` bị CRLF, `minio-init` chết; commit `105736e`), `docker compose up`
không build 5 image job (profile `jobs`), baseline giám sát phải nạp bằng
`scripts/upload_monitoring_baseline.py`, `amazone_data/` nằm ngoài git, `load_incoming_batch.py`
lỗi UTF-8 trên console Windows (commit `9168241`), README ghi sai Airflow bật riêng. Mặc định
`TRAIN_CANDIDATES` đổi thành `gru4rec,sasrec,gru4rec_sum` (ADR 0016); chạy lại cho thấy gru4rec vẫn
thắng (val 0,0847 trùng Bảng 4.14), sasrec 0,0861 chưa vượt 1 sai số chuẩn. Chi tiết:
`runbook.md` mục "Máy mới / clone sạch".

**2026-11-24 — Jenkins build #13 (commit `552b6ab`):** xanh, ~11 phút, tự chạy nhờ
`pollSCM`; lint, 49 + 15 unit test, 23 integration, 5 test baseline trên MinIO, skew,
5 model smoke đều pass, và **cả 8 image đã lên Docker Hub tag `552b6ab`** (lỗi mạng của
build #12 không lặp lại). `catchError` đã là `UNSTABLE` nhưng nhánh lỗi chưa bị kích
hoạt, nên chưa thấy build vàng.

**2026-11-24 — Jenkins build #12 (commit `86591f8`, ADR 0013–0015):** push 13 commit
(giai đoạn A, B, F của `side_doc/SPEC-retrain-loop-and-promote-gate.md`); `pollSCM` tự
chạy, ~16 phút. Mọi test mới pass trên Jenkins (49 + 15 unit, 23 integration, 5 test
baseline trên MinIO, 5 model smoke). `Build & Push` đẩy 7/8 image (`transform` timeout
proxy tới Docker Hub) mà build vẫn xanh; đã đổi `catchError` sang `UNSTABLE` (chưa chạy
lại). Image `transform:86591f8` không có trên Docker Hub; tag `552b6ab` của build #13
đã đủ bộ nên không cần bù.

**2026-11-24 — Sửa Jenkins đợt 2 (ADR 0011 mục 5–7), đã push, build #10 và #11 xanh (6,8 phút khi cache ấm):** `Build & Push`
chỉ tag lại image tag SHA đã test (trước đó push nhầm bản cũ cho 3 image),
Model Smoke Test `--no-deps` + `down` ở `post.always` (build #7/#8 bỏ sót ~9
container mỗi lần, làm build #9 fail), Jenkins có buildx. Ghim `fastapi`/`uvicorn`
trong `serving.txt`. Airflow đã đọc `IMAGE_TAG` từ Phase 8 (kiểm chứng task chạy
từ image `:7156423`), mô tả "latest" cũ chỉ là tài liệu lỗi thời.

**2026-11-24 — Bảo trì Iceberg (ADR 0012):** `compact_iceberg` compact thêm Silver,
job mới `expire_snapshots` gỡ snapshot quá 7 ngày và xoá file mà snapshot đó
dùng riêng (PyIceberg 0.12 chỉ sửa metadata, đã đo). 6 integration test pass,
kiểm tra đột biến bắt được lỗi xoá nhầm file đang dùng. Chưa xoá thật trên bảng
thật vì chưa snapshot nào đủ cũ; `pollSCM` đã được xác nhận (build #8 tự chạy,
xanh).

**2026-11-24 — Jenkins chạy thật (ADR 0011):** build #7 (commit `87b0837`) xanh
cả 6 stage trong khoảng 16,7 phút, gồm 17 integration test, skew test, 2 model
smoke test (AGF) và đẩy 8 image lên Docker Hub tag `87b0837`. Sáu build trước
lộ bốn chỗ lệch thiết kế (chạy `root`, `COMPOSE_FILE` cho mọi stage, workspace
cố định, thiếu bước extract) — đã sửa và ghi ở ADR 0011. Cùng ngày: nguyên nhân
8 dòng fixture không vào Bronze là state dlt cục bộ cũ (`make clean` đã sửa,
`phase-10-agf.md` mục 7.3); kiểm tra bộ phát hiện drift của Evidently trên lô
tổng hợp (7.4).

**2026-11-24 — Silver tăng dần (ADR 0010, không đổi trạng thái phase nào):**
`build_silver` chỉ xử lý Bronze nạp sau watermark `_ingested_at` lưu trong
properties của bảng Silver rồi upsert; cờ `--full-refresh` tính lại toàn bộ.
Đã chạy thật: lần 2 không đổi gì (0 dòng, không snapshot mới), thêm 1 tương
tác qua `/interact` → Silver tăng đúng 1 dòng, `dag_transform` xanh. Gold vẫn
tính lại toàn bộ. Chi tiết: `modules/phase-2-lakehouse.md` mục 2.9.

**Phase 10 (2026-11-14)** — model chính đổi sang **AGF-GRU4Rec** (repo thực
nghiệm `../experiment/`, ADR 0008): `libs` 0.7.0 thêm `ranking/agf/`; job
`train_agf` (L = 10, text MiniLM, baseline popularity cùng split); serving
chấm bằng bảng `H` tính trước; cột `category_path` mới từ `source-db` tới
`gold.item_features`. **2026-11-19**: đã cold start với bộ `Video_Games`, chạy tay
extract → Bronze → Silver → Gold → user_features → Feast → train → promote →
similar_items, serving nạp model v1 và UI gợi ý đúng (AGF `val_ndcg_at_10`
0,0913 vs Pop 0,0444). Kết quả chi tiết: `phase-10-agf.md` mục 7,
`model_card.md`. **2026-11-24**: Airflow (`dag_transform`, `dag_training`) và monitoring
(Prometheus/Grafana, `dag_monitoring`) đã chạy với model mới — `phase-10-agf.md`
mục 7.4. **2026-11-24 (muộn)**: đã demo drift thật bằng lô `incoming/` và chạy khép
kín drift → retrain → promote (v8) — `phase-10-agf.md` mục 7.5–7.7.


**Toàn bộ MVP1 (Phase 0–8) đã hoàn thành.** Không còn phase nào "kế tiếp"
theo `de-xuat-trien-khai.md` — Phase 9 (sequence model) đã gộp vào Phase 4
từ ADR 0004. Việc còn lại từ đây là vận hành/mở rộng, không phải code mới
bắt buộc — xem "Việc còn để lại" ở cuối mỗi `docs/modules/phase-N-*.md`.

Phase 8 (CI/CD, chi tiết ở [phase-8-cicd.md](modules/phase-8-cicd.md)) —
`git init` lần đầu tiên cho project (đã là gap có sẵn từ Phase 0, chặn cả
tag ảnh theo git SHA lẫn CI/CD thật — nay đã giải quyết), `Jenkinsfile` 6
stage (ADR 0005) đã validate qua chính API linter của Jenkins, mọi stage đã
chạy thật thủ công trên stack cô lập (`reco-ci-test`, không đụng stack dev)
và pass: 16 unit test (tách 3 image), 5 integration test, lint sạch,
model-smoke-test (fixture fixed-seed, không cần Iceberg/MLflow server), 2
test mới — train/serve skew (Gold vs Feast/Redis thật) và model-reload
(train 2 version thật, flip alias `production`, xác nhận `serving` tự nhận
version mới không cần restart). 4 tài liệu mới: `architecture.md`,
`runbook.md` (có quy trình rollback model), `data_dictionary.md`,
`model_card.md`. Đã chạy thật qua Jenkins từ 2026-11-24 (xem đầu mục này
và ADR 0011); `pollSCM` đã xác nhận ở build #8.

## Việc còn lại để hoàn thiện project (rà soát 2026-10-11)

Không còn phase bắt buộc; các điểm dưới đây là hạn chế đã xác nhận qua rà
soát, theo thứ tự ưu tiên đề xuất (chưa làm, chưa có code):

1. ~~Airflow vẫn chạy image tag `latest`~~ — mô tả này đã lỗi thời từ Phase 8:
   `JobDockerOperator` đọc tên image từ `docker compose config` nên theo
   `IMAGE_TAG` trong `.env`. Đã kiểm chứng 2026-11-24 (task chạy từ image
   `:7156423`); cách dùng ở `runbook.md` mục "Chạy DAG bằng image của CI".
2. ~~CI/CD chưa chạy thật qua Jenkins~~ — đã chạy xanh 2026-11-24 (ADR 0011);
   `GIT_SHA` đã xác nhận. `pollSCM` đã xác nhận bằng build #8 (tự chạy, xanh).
3. ~~Chất lượng model thấp (NDCG@10 ≈ 0.008), chưa có baseline~~ → Phase 10
   (AGF + baseline popularity log cùng run); số đo thật trên Video_Games:
   `val_ndcg_at_10` 0,0913–0,0920 so với Pop 0,0444 (`model_card.md`).
   `incoming/` đã nạp 2026-11-24 (Silver 18.456 dòng); `test.parquet` dùng cho demo drift
   thì chưa cần.
4. ~~Vòng lặp drift → retrain chưa khép kín~~ — đã khép (ADR 0013–0015). Trước đó: mọi DAG `schedule=None`,
   Evidently không kích hoạt `dag_training`, `/interact` chỉ ghi hành động
   "mua" (chưa có impression/click để tính online metric). Spec:
   `side_doc/SPEC-retrain-loop-and-promote-gate.md`. **Phần A và B đã làm
   2026-11-24** (cổng promote so cùng split, ADR 0013; `retrain_decision`,
   `refresh_baseline`, `dag_continuous_training`, ADR 0014; đã chạy thật: v8 được
   promote, chạy lại thì `retrain=false`). **Phần F (đa ứng viên) đã làm
   2026-11-24** (ADR 0015, `TRAIN_CANDIDATES`; từ 2026-11-25 mặc định chạy ba ứng viên, ADR 0016).
5. **Chưa có Alertmanager.** ~~`expire_snapshots`~~ đã làm (ADR 0012); chưa chạy xoá thật vì chưa snapshot nào quá 7 ngày.
6. ~~`fastapi`/`uvicorn` chưa ghim~~ — đã ghim 2026-11-24 (`fastapi==0.163.2`,
   `uvicorn[standard]==0.34.0`, ADR 0007); `redis` cố ý không ghim vì feast cap `<5`.

## Lịch sử các phase trước Phase 8

## Ghi chú kiểm thử thủ công Phase 0→3 (2026-09-27)

Trước khi bắt đầu Phase 4, chạy lại thủ công toàn bộ pipeline Phase 0→3 từ
cold start và phát hiện 1 bug mất dữ liệu thật ở Phase 1 (watermark tiến
theo batch nội bộ nhưng Phase 2 chỉ nạp Bronze từ run Postgres có
`status='succeeded'` — một run bị crash giữa chừng khiến ~13.000/16.230
dòng `interactions` bị kẹt vĩnh viễn, không nạp được vào Bronze). Đã sửa tận
gốc bằng cách chuyển Phase 1 sang dùng `dlt.sources.incremental` thay vì
watermark tự viết trong Postgres — xem
[ADR 0006](decisions/0006-dlt-native-incremental-extract.md),
`docs/modules/phase-1-extract-watermark.md` mục 8 và
`docs/modules/phase-2-lakehouse.md` mục 4.3. Đã kiểm chứng lại: Bronze đạt
đủ 1565/1565 products và 16230/16230 interactions.

## ADR đã ghi nhận

Xem `docs/decisions/` — đánh số tăng dần, mỗi file là một quyết định lệch
khỏi `de-xuat-trien-khai.md`/`bao-cao-ky-thuat.md`:

- [0001](decisions/0001-lakekeeper-thay-rest-catalog-tu-viet.md) — Dùng
  Lakekeeper thay vì tự cấu hình REST Catalog
- [0002](decisions/0002-mlflow-som-o-phase-0.md) — Dựng hạ tầng MLflow ngay
  ở Phase 0 thay vì Phase 4
- [0003](decisions/0003-extract-writes-directly-to-minio.md) — Extract ghi
  thẳng lên MinIO thay vì Parquet cục bộ
- [0004](decisions/0004-gru-sequence-model-thay-lightgbm.md) — GRU (sequence
  model) thay LightGBM làm model chính; Phase 9 gộp vào Phase 4
- [0005](decisions/0005-jenkins-thay-github-actions.md) — Jenkins thay
  GitHub Actions cho CI/CD (Phase 8, đã áp dụng)
- [0006](decisions/0006-dlt-native-incremental-extract.md) — dlt sở hữu
  cursor + state của extract (Phase 1), thay watermark tự viết trong
  Postgres — sửa bug mất dữ liệu phát hiện khi test thủ công 2026-09-27
- [0007](decisions/0007-downgrade-feast-for-mlflow-compat.md) — Hạ
  `feast` 0.66.0 → 0.55.0 (Phase 5) — xung đột dependency thật với
  `mlflow-skinny` khi `serving` cần dùng cả 2 cùng lúc
- [0008](decisions/0008-agf-gru4rec-thay-gru4rec.md) — AGF-GRU4Rec thay
  GRU4Rec chỉ-ID làm model chính (chọn ở repo thực nghiệm), thêm cột
  `category_path` (Phase 10)
- [0009](decisions/0009-pin-s3fs-remote-signing.md) — Ghim `s3fs`/`fsspec`
  2026.1.0 cho image dùng PyIceberg + remote signing (Lakekeeper)
- [0010](decisions/0010-silver-incremental.md) — Silver tăng dần (watermark
  `_ingested_at` + upsert) thay cho tính lại toàn bộ
- [0011](decisions/0011-jenkins-chay-that-dieu-chinh.md) — Điều chỉnh Jenkins
  khi chạy thật: `root`, `COMPOSE_FILE` mọi stage, workspace cố định, bước extract
- [0012](decisions/0012-iceberg-maintenance-expire-snapshots.md) — Bảo trì Iceberg:
  compact Silver và `expire_snapshots` có xoá file
- [0013](decisions/0013-promote-so-cung-split.md) — Cổng promote chấm champion trên
  cùng split của challenger (`>` chặt, fallback `legacy`)
- [0015](decisions/0015-nhieu-ung-vien-agf-chon-tren-valid.md) — Nhiều ứng viên AGF
  mỗi lần train, chọn trên valid (hơn mặc định và vượt 1 SE), chỉ đăng ký người thắng
- [0016](decisions/0016-ba-ung-vien-la-mac-dinh.md) — Ba ứng viên AGF (`gru4rec,sasrec,gru4rec_sum`)
  là mặc định của compose/`.env.example` thay vì một ứng viên
- [0014](decisions/0014-vong-lap-drift-retrain.md) — Vòng lặp drift → retrain:
  quyết định ở job, baseline dịch theo model production, `dag_continuous_training`
