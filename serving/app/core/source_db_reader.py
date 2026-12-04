"""Đường đọc source-db của serving (ADR 0017): thông tin sản phẩm và danh
sách user cho UI. Chỉ đọc (`conn.read_only`), nạp định kỳ vào bộ nhớ bởi
`FallbackCatalog`/`UserCatalog` — không query theo từng request. Độ phổ biến
và tập ứng viên vẫn lấy từ Gold (`fallback.py`).

Trả về đúng dạng dòng mà các hàm thuần trong `user_catalog.py`/`fallback.py`
nhận, để dùng lại nguyên logic.
"""

from __future__ import annotations

import psycopg
from psycopg.rows import dict_row


def _connect(dsn: str) -> psycopg.Connection:
    conn = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=3)
    conn.read_only = True
    return conn


def fetch_user_rows(dsn: str) -> list[dict]:
    """`sequence_length` = số dòng `interactions` của user (giữ tên cột cũ
    để `rank_users_by_activity` và response `/users` không đổi)."""
    with _connect(dsn) as conn:
        return conn.execute(
            """
            SELECT u.user_id, COUNT(i.product_id) AS sequence_length
            FROM users u
            LEFT JOIN interactions i ON i.user_id = u.user_id
            GROUP BY u.user_id
            """
        ).fetchall()


def fetch_product_rows(dsn: str) -> list[dict]:
    """Kèm `num_purchases`/`num_views` đếm từ `interactions` — chỉ dùng xếp
    hạng phổ biến tạm khi Gold chưa có (`FallbackCatalog.popular_items`).
    Đếm cùng định nghĩa với `gold.item_features` để thứ hạng trước/sau khi
    có Gold nhất quán."""
    with _connect(dsn) as conn:
        return conn.execute(
            """
            SELECT p.product_id, p.title, p.category, p.price, p.image_url, p.is_active,
                   COUNT(i.product_id) FILTER (WHERE i.event_type = 'purchase') AS num_purchases,
                   COUNT(i.product_id) FILTER (WHERE i.event_type = 'rating') AS num_ratings,
                   COUNT(i.product_id) FILTER (WHERE i.event_type = 'view') AS num_views
            FROM products p
            LEFT JOIN interactions i ON i.product_id = p.product_id
            GROUP BY p.product_id
            """
        ).fetchall()


def fetch_user_events(dsn: str, user_id: str, limit: int) -> list[tuple[str, str | None]]:
    """`(product_id, iso_time)` gần nhất của user, cũ nhất trước — cùng dạng
    `sequence_source.fetch_historical_events`; dự phòng khi Feast chưa có."""
    with _connect(dsn) as conn:
        rows = conn.execute(
            """
            SELECT product_id, event_time FROM interactions
            WHERE user_id = %s ORDER BY event_time DESC LIMIT %s
            """,
            (user_id, limit),
        ).fetchall()
    return [
        (row["product_id"], row["event_time"].isoformat() if row["event_time"] else None)
        for row in reversed(rows)
    ]


def fetch_user_product_ids(dsn: str, user_id: str) -> set[str]:
    """Mọi sản phẩm user đã từng tương tác — để trang chủ không gợi ý lại."""
    with _connect(dsn) as conn:
        rows = conn.execute(
            "SELECT DISTINCT product_id FROM interactions WHERE user_id = %s", (user_id,)
        ).fetchall()
    return {row["product_id"] for row in rows}
