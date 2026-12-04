"""Danh sách user để UI cho chọn sẵn thay vì nhập tay `user_id`.

Đọc từ source-db (`users` + số dòng `interactions`, ADR 0017), không phụ
thuộc `gold.user_features` — nên UI có user ngay cả trước khi chạy pipeline.
Sắp theo số tương tác giảm dần: user có nhiều lịch sử nhất lên đầu, cho ra
gợi ý "có nghĩa" nhất khi demo.
"""

from __future__ import annotations

import asyncio
import logging

from serving.app.core.source_db_reader import fetch_user_rows

logger = logging.getLogger(__name__)


def rank_users_by_activity(rows: list[dict], top_n: int) -> list[dict]:
    """Pure step (unit-testable without a database): most active first, ties
    broken by `user_id` so the order is deterministic."""
    ranked = sorted(rows, key=lambda row: (-(row.get("sequence_length") or 0), row["user_id"]))
    return [
        {"user_id": row["user_id"], "sequence_length": int(row.get("sequence_length") or 0)}
        for row in ranked[:top_n]
    ]


class UserCatalog:
    def __init__(self, refresh_interval_seconds: int, top_n: int, source_db_dsn: str) -> None:
        self._source_db_dsn = source_db_dsn
        self._refresh_interval_seconds = refresh_interval_seconds
        self._top_n = top_n
        self._users: list[dict] = []
        self._task: asyncio.Task | None = None

    def users(self) -> list[dict]:
        return self._users

    def _load_once(self) -> None:
        self._users = rank_users_by_activity(fetch_user_rows(self._source_db_dsn), self._top_n)

    async def _refresh_loop(self) -> None:
        while True:
            await asyncio.sleep(self._refresh_interval_seconds)
            try:
                await asyncio.to_thread(self._load_once)
            except Exception:  # noqa: BLE001 - refresh must never crash the loop
                logger.exception("User catalog refresh failed; keeping previous data")

    def start(self) -> None:
        try:
            self._load_once()
        except Exception:  # noqa: BLE001 - startup must not crash if source-db is briefly unreachable
            logger.exception("Initial user catalog load failed (source-db); will retry on next refresh")
        self._task = asyncio.create_task(self._refresh_loop())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
