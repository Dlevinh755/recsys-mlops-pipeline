"""`GET /recommend/homepage` — Definition of Done (Phase 5) requires 3
branches to all return 200: cache hit, cache miss with a real model, and
model/feature unavailable (fallback), never a 5xx.

Items the user has already interacted with are never recommended again
(both branches): full history from source-db + this session's Redis items,
falling back to the Feast sequence if source-db is unreachable.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request

from serving.app.core import cache, recency_boost
from serving.app.core.sequence_source import fetch_historical_events, fetch_recent_items
from serving.app.core.source_db_reader import fetch_user_product_ids
from serving.app.schemas.models import HomepageResponse, RecommendedItem

logger = logging.getLogger(__name__)
router = APIRouter()


def _item(state, product_id: str, score: float) -> RecommendedItem:
    return RecommendedItem(product_id=product_id, score=score, **state.fallback.metadata(product_id))


def _seen_items(state, user_id: str, recent_items: list[str]) -> set[str]:
    seen = set(recent_items)
    try:
        seen |= fetch_user_product_ids(state.settings.source_db_dsn, user_id)
    except Exception:  # noqa: BLE001 - best-effort, never 5xx
        logger.warning("source-db history lookup failed for %s; using Feast sequence", user_id)
        try:
            seen |= {item for item, _ in fetch_historical_events(state.feature_store, user_id)}
        except Exception:  # noqa: BLE001
            logger.warning("Feast history lookup failed for %s; excluding session items only", user_id)
    return seen


def _fallback_response(state, user_id: str, seen: set[str]) -> HomepageResponse:
    unseen = [item for item in state.fallback.popular_ranked() if item not in seen]
    return HomepageResponse(
        user_id=user_id,
        items=[_item(state, product_id, 0.0) for product_id in unseen[: state.settings.homepage_top_n]],
        source="fallback",
    )


@router.get("/recommend/homepage", response_model=HomepageResponse)
def homepage(user_id: str, request: Request) -> HomepageResponse:
    state = request.app.state
    cache_key = cache.homepage_key(user_id)
    cached = cache.get_cached(state.redis_client, cache_key)
    if cached is not None:
        return HomepageResponse(**cached)

    recent_items = fetch_recent_items(state.redis_client, user_id)
    seen = _seen_items(state, user_id, recent_items)
    candidates = [item for item in state.fallback.active_items() if item not in seen]
    ranker = state.model_loader.get_ranker(state.redis_client, state.feature_store)

    if ranker is None or not candidates:
        response = _fallback_response(state, user_id, seen)
    else:
        scores = ranker.predict(user_id, candidates)
        ranked = sorted(zip(candidates, scores), key=lambda pair: pair[1], reverse=True)
        ranked_ids = [product_id for product_id, _ in ranked]
        score_by_id = dict(ranked)

        if all(score == 0.0 for _, score in ranked):
            # `ranker.predict()` returns all-neutral scores for a true
            # cold-start user (no sequence anywhere) — fall back instead of
            # presenting an arbitrarily-ordered list as if it were ranked.
            response = _fallback_response(state, user_id, seen)
        else:
            similar_by_id = {
                item: recency_boost.fetch_similar_items(state.redis_client, item)
                for item in recent_items
            }
            # Only items the model already ranks near the top may be boosted,
            # so a session item's neighbours never override the model outright.
            boosted_ids = recency_boost.boost(
                ranked_ids, recent_items, similar_by_id, window=state.settings.boost_window
            )
            top_ids = boosted_ids[: state.settings.homepage_top_n]
            response = HomepageResponse(
                user_id=user_id,
                items=[_item(state, product_id, score_by_id.get(product_id, 0.0)) for product_id in top_ids],
                source="model",
            )

    cache.set_cached(state.redis_client, cache_key, response.model_dump(), state.settings.cache_ttl_seconds)
    return response
