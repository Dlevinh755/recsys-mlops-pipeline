from __future__ import annotations

import unittest

from serving.app.core.fallback import rank_items_by_popularity


class RankItemsByPopularityTest(unittest.TestCase):
    def test_sorts_by_purchases_then_views_descending(self) -> None:
        rows = [
            {"product_id": "low", "num_purchases": 1, "num_views": 100},
            {"product_id": "high", "num_purchases": 10, "num_views": 5},
            {"product_id": "mid", "num_purchases": 5, "num_views": 5},
        ]
        self.assertEqual(rank_items_by_popularity(rows), ["high", "mid", "low"])

    def test_missing_counts_treated_as_zero(self) -> None:
        rows = [
            {"product_id": "no_data", "num_purchases": None, "num_views": None},
            {"product_id": "some_views", "num_purchases": 0, "num_views": 3},
        ]
        self.assertEqual(rank_items_by_popularity(rows), ["some_views", "no_data"])

    def test_ratings_count_as_purchases(self) -> None:
        rows = [
            {"product_id": "fixture", "num_purchases": 2, "num_ratings": 0, "num_views": 1},
            {"product_id": "reviewed", "num_purchases": 0, "num_ratings": 150, "num_views": 0},
        ]
        self.assertEqual(rank_items_by_popularity(rows), ["reviewed", "fixture"])

    def test_ties_break_on_product_id(self) -> None:
        rows = [{"product_id": "b"}, {"product_id": "a"}]
        self.assertEqual(rank_items_by_popularity(rows), ["a", "b"])

    def test_empty_catalog_yields_empty_list(self) -> None:
        self.assertEqual(rank_items_by_popularity([]), [])


if __name__ == "__main__":
    unittest.main()


class BuildItemMetadataTest(unittest.TestCase):
    def test_description_combines_category_and_price(self) -> None:
        from serving.app.core.fallback import build_item_metadata

        meta = build_item_metadata({"title": "T", "category": "Phones", "price": 12.5, "image_url": "u"})
        self.assertEqual(meta, {"title": "T", "description": "Phones · $12.50", "image_url": "u"})

    def test_description_falls_back_to_category_without_price(self) -> None:
        from serving.app.core.fallback import build_item_metadata

        self.assertEqual(build_item_metadata({"title": "T", "category": "Phones"})["description"], "Phones")


class RankUsersTest(unittest.TestCase):
    def test_most_active_first_and_truncated(self) -> None:
        from serving.app.core.user_catalog import rank_users_by_activity

        rows = [
            {"user_id": "b", "sequence_length": 3},
            {"user_id": "a", "sequence_length": 3},
            {"user_id": "c", "sequence_length": 10},
        ]
        self.assertEqual([u["user_id"] for u in rank_users_by_activity(rows, 2)], ["c", "a"])


class SearchPoolTest(unittest.TestCase):
    def test_gold_order_first_then_db_only_products(self) -> None:
        from serving.app.core.fallback import search_pool

        self.assertEqual(search_pool(["b", "a"], ["a", "b", "c"]), ["b", "a", "c"])


class FallbackCatalogSourcesTest(unittest.TestCase):
    """ADR 0017: metadata comes from source-db and must load even when Gold
    is missing (before the pipeline has ever run)."""

    def test_metadata_loads_when_gold_unavailable(self) -> None:
        from unittest import mock

        from serving.app.core import fallback

        rows = [
            {"product_id": "p0", "title": "T0", "category": "C", "price": 1, "image_url": None, "is_active": True,
             "num_purchases": 0, "num_views": 0},
            {"product_id": "p1", "title": "T1", "category": "C", "price": 2, "image_url": None, "is_active": True,
             "num_purchases": 5, "num_views": 0},
            {"product_id": "p2", "title": "T2", "category": "C", "price": None, "image_url": None, "is_active": False,
             "num_purchases": 9, "num_views": 0},
        ]
        catalog = fallback.FallbackCatalog(300, 10, "postgresql://unused")
        with mock.patch.object(fallback, "fetch_product_rows", return_value=rows), mock.patch.object(
            fallback, "get_catalog", side_effect=RuntimeError("no gold yet")
        ):
            catalog._load_once()
        self.assertEqual(catalog.metadata("p1")["title"], "T1")
        self.assertEqual(catalog.active_items(), [])
        self.assertEqual(catalog.search("t1", 10), ["p1"])
        self.assertEqual(catalog.search("t2", 10), [])  # inactive p2 excluded
        # No Gold yet: homepage fallback uses provisional source-db popularity.
        self.assertEqual(catalog.popular_items(), ["p1", "p0"])
