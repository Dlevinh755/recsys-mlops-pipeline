"""Popularity fallback + active-item candidate pool — used whenever the
model isn't loaded yet or a user has no usable sequence at all (true
cold-start), and as the candidate pool `homepage.py` scores on the happy
path.

Loaded once at startup and refreshed periodically — cheap at this catalog
size (~1.5k products), so no separate `jobs/candidates/popular_items.py`
batch job/Redis materialization is needed (see
`docs/modules/phase-5-serving.md`). Two sources, refreshed independently
(ADR 0017):

- popularity order + candidate pool: `gold.item_features` (aggregates the
  pipeline computes);
- display metadata (title/category/price/image): `products` in source-db,
  read-only, so it is never a stale batch snapshot and exists before the
  pipeline has ever run.
"""

from __future__ import annotations

import asyncio
import logging

from reco_mlops_libs.iceberg.catalog import get_catalog
from reco_mlops_libs.iceberg.schema_contracts import gold_item_features

from serving.app.core.source_db_reader import fetch_product_rows

logger = logging.getLogger(__name__)


def rank_items_by_popularity(rows: list[dict]) -> list[str]:
    """Pure sort step, factored out for unit testing without Iceberg — each
    row is expected to have `product_id`, `num_purchases`, `num_ratings`,
    `num_views` (missing/`None` values treated as 0).

    A rating counts as a purchase: the Amazon data is almost all `rating`
    events (reviews written after buying) and has almost no explicit
    `purchase`, so ranking on `num_purchases` alone put the few fixture
    products first and left the rest tied. Ties break on `product_id` so the
    order is deterministic."""
    ranked = sorted(
        rows,
        key=lambda row: (
            -((row.get("num_purchases") or 0) + (row.get("num_ratings") or 0)),
            -(row.get("num_views") or 0),
            row["product_id"],
        ),
    )
    return [row["product_id"] for row in ranked]


def build_item_metadata(row: dict) -> dict[str, str | None]:
    """`title`/`image_url` straight from the row; `description` is
    synthesized from `category` + `price` because the real `description`
    column (from `products`) is always NULL for this dataset — Amazon seed
    data has no real product description text (see `amazone_data/DATA.md`).
    Pure function, factored out for unit testing without Iceberg."""
    category = row.get("category")
    price = row.get("price")
    if category and price is not None:
        description = f"{category} · ${float(price):.2f}"
    else:
        description = category or None
    return {
        "title": row.get("title"),
        "description": description,
        "image_url": row.get("image_url"),
    }


def search_items(
    active_items: list[str], metadata_by_id: dict[str, dict[str, str | None]], query: str, limit: int
) -> list[str]:
    """Pure step (unit-testable without Iceberg): every whitespace-separated
    token of `query` must appear (case-insensitive) in the product's title or
    category/price text. `active_items` is already popularity-ordered, so
    results keep that order — the most popular match comes first."""
    tokens = query.lower().split()
    if not tokens:
        return []
    matches: list[str] = []
    for product_id in active_items:
        meta = metadata_by_id.get(product_id) or {}
        haystack = f"{meta.get('title') or ''} {meta.get('description') or ''}".lower()
        if all(token in haystack for token in tokens):
            matches.append(product_id)
            if len(matches) >= limit:
                break
    return matches


def search_pool(active_items: list[str], db_active_ids: list[str]) -> list[str]:
    """Pure step: Gold candidates first (popularity order), then active
    products that exist in source-db but haven't reached Gold yet."""
    seen = set(active_items)
    return active_items + [product_id for product_id in db_active_ids if product_id not in seen]


class FallbackCatalog:
    def __init__(self, refresh_interval_seconds: int, top_n: int, source_db_dsn: str) -> None:
        self._source_db_dsn = source_db_dsn
        self._refresh_interval_seconds = refresh_interval_seconds
        self._top_n = top_n
        self._active_items: list[str] = []
        self._db_active_ids: list[str] = []
        self._db_popular: list[str] = []
        self._metadata_by_id: dict[str, dict[str, str | None]] = {}
        self._task: asyncio.Task | None = None

    def active_items(self) -> list[str]:
        """Full Gold catalog, most popular first — used both as the candidate
        pool for `ranker.predict()` and (truncated) as the fallback list."""
        return self._active_items

    def popular_ranked(self) -> list[str]:
        """Full popularity order: Gold; before Gold exists, a provisional
        ranking counted from source-db so the homepage is not empty (ADR 0017
        addendum). Untruncated so callers can filter, then cut to top-N."""
        return self._active_items or self._db_popular

    def popular_items(self) -> list[str]:
        return self.popular_ranked()[: self._top_n]

    def metadata(self, product_id: str) -> dict[str, str | None]:
        """`title`/`description`/`image_url` from source-db, preloaded by
        `_load_metadata()` — no per-request query."""
        return self._metadata_by_id.get(product_id, {"title": None, "description": None, "image_url": None})

    def search(self, query: str, limit: int) -> list[str]:
        return search_items(search_pool(self._active_items, self._db_active_ids), self._metadata_by_id, query, limit)

    def _load_popularity(self) -> None:
        table = get_catalog().load_table(gold_item_features.TABLE_IDENTIFIER)
        rows = table.scan(selected_fields=("product_id", "num_purchases", "num_ratings", "num_views")).to_arrow().to_pylist()
        self._active_items = rank_items_by_popularity(rows)

    def _load_metadata(self) -> None:
        rows = fetch_product_rows(self._source_db_dsn)
        self._metadata_by_id = {row["product_id"]: build_item_metadata(row) for row in rows}
        active_rows = [row for row in rows if row["is_active"]]
        self._db_active_ids = sorted(row["product_id"] for row in active_rows)
        self._db_popular = rank_items_by_popularity(active_rows)

    def _load_once(self) -> None:
        # Each source fails independently and keeps its previous data, so
        # source-db metadata is available even before Gold exists.
        for name, loader in (("source-db metadata", self._load_metadata), ("Gold popularity", self._load_popularity)):
            try:
                loader()
            except Exception:  # noqa: BLE001 - refresh must never crash; keep previous data
                logger.exception("Fallback catalog: %s load failed; keeping previous data", name)

    async def _refresh_loop(self) -> None:
        while True:
            await asyncio.sleep(self._refresh_interval_seconds)
            await asyncio.to_thread(self._load_once)

    def start(self) -> None:
        self._load_once()
        self._task = asyncio.create_task(self._refresh_loop())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
