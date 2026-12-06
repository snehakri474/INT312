"""Online Recommendation Serving & Cache Management Service."""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence, Tuple

from backend.extensions import db
from backend.models.movie import Movie, MovieSimilarity
from backend.models.rating import Rating
from backend.models.recommendation import RecommendationCache
from recommender.predictor import ItemCFPredictor, MovieMeta, NeighborEdge, RecommendationItem


def _movie_to_meta(movie: Movie) -> MovieMeta:
    return MovieMeta(
        movie_id=movie.id,
        title=movie.clean_title or movie.title,
        genres=movie.genres_list,
        avg_rating=float(movie.avg_rating or 0.0),
        rating_count=int(movie.rating_count or 0),
        release_year=movie.release_year,
    )


def _apply_volume_confidence(rows: Sequence[MovieSimilarity]) -> List[Tuple[MovieSimilarity, float]]:
    """Dampen low-co-rating outliers when high-support edges exist for a movie."""
    if not rows:
        return []
    max_count = max(int(r.co_rating_count) for r in rows)
    scored: List[Tuple[MovieSimilarity, float]] = []
    for r in rows:
        sim = float(r.similarity)
        if max_count >= 100:
            # Smoothly penalize tiny-sample co-rating flukes (< 75 co-ratings)
            sim = sim * min(1.0, float(r.co_rating_count) / 75.0)
        scored.append((r, sim))
    scored.sort(key=lambda item: (-item[1], -int(item[0].co_rating_count), item[0].neighbor_id))
    return scored


def _db_neighbor_lookup(movie_ids: Sequence[int]) -> Dict[int, List[NeighborEdge]]:
    """Batch-load MapReduce similarity edges only for the requested source movie IDs."""
    if not movie_ids:
        return {}
    rows = (
        MovieSimilarity.query.filter(MovieSimilarity.movie_id.in_(list(movie_ids)))
        .order_by(MovieSimilarity.movie_id.asc(), MovieSimilarity.similarity.desc())
        .all()
    )
    grouped: Dict[int, List[MovieSimilarity]] = {}
    for row in rows:
        grouped.setdefault(row.movie_id, []).append(row)

    adj: Dict[int, List[NeighborEdge]] = {}
    for mid, m_rows in grouped.items():
        adj[mid] = [
            NeighborEdge(
                neighbor_id=row.neighbor_id,
                similarity=round(eff_sim, 6),
                co_rating_count=int(row.co_rating_count),
            )
            for row, eff_sim in _apply_volume_confidence(m_rows)
        ]
    return adj


def refresh_user_recommendations(user_id: int, limit: int = 24) -> List[Dict[str, object]]:
    """Recompute personalized recommendations using MapReduce item similarities and cache them."""
    user_rating_rows = Rating.query.filter_by(user_id=user_id).all()
    user_ratings: Dict[int, float] = {r.movie_id: float(r.rating) for r in user_rating_rows}

    rated_ids = list(user_ratings.keys())
    adjacency = _db_neighbor_lookup(rated_ids)

    # Collect all candidate movie IDs referenced by user ratings or their CF neighbors
    needed_movie_ids = set(rated_ids)
    for edges in adjacency.values():
        for edge in edges:
            needed_movie_ids.add(edge.neighbor_id)

    movie_meta: Dict[int, MovieMeta] = {}
    if needed_movie_ids:
        movies = Movie.query.filter(Movie.id.in_(list(needed_movie_ids))).all()
        for m in movies:
            movie_meta[m.id] = _movie_to_meta(m)

    # Load a curated pool of acclaimed popular movies for cold-start or sparse fallback
    fallback_movies = (
        Movie.query.filter(Movie.rating_count >= 5)
        .order_by(Movie.popularity_score.desc(), Movie.avg_rating.desc())
        .limit(120)
        .all()
    )
    if not fallback_movies:
        fallback_movies = (
            Movie.query.order_by(Movie.avg_rating.desc(), Movie.id.asc())
            .limit(120)
            .all()
        )
    fallback_meta = [_movie_to_meta(m) for m in fallback_movies]
    for m in fallback_movies:
        movie_meta.setdefault(m.id, _movie_to_meta(m))

    predictor = ItemCFPredictor(similarity_graph=adjacency)
    recs: List[RecommendationItem] = predictor.recommend_for_user(
        user_ratings=user_ratings,
        movie_meta=movie_meta,
        fallback_candidates=fallback_meta,
        limit=limit,
    )

    # Replace cached recommendations atomically for this user
    RecommendationCache.query.filter_by(user_id=user_id).delete()
    db.session.flush()

    valid_movie_ids = set(movie_meta.keys())
    cache_rows: List[RecommendationCache] = []
    for idx, rec in enumerate(recs, start=1):
        if rec.movie_id not in valid_movie_ids:
            continue
        cache_rows.append(
            RecommendationCache(
                user_id=user_id,
                movie_id=rec.movie_id,
                predicted_rating=rec.predicted_rating,
                confidence=rec.confidence,
                reason_type=rec.reason_type,
                reason=rec.reason,
                driver_movie_id=rec.driver_movie_id,
                driver_movie_title=rec.driver_movie_title,
                driver_user_rating=rec.driver_user_rating,
                similarity_score=rec.similarity_score,
                matching_genres=json.dumps(rec.matching_genres or []),
                is_fallback=rec.is_fallback,
                rank=idx,
            )
        )
    if cache_rows:
        db.session.add_all(cache_rows)
    db.session.commit()

    return get_cached_recommendations(user_id, limit=limit)


def get_cached_recommendations(user_id: int, limit: int = 24) -> List[Dict[str, object]]:
    """Fetch cached recommendations or compute them if cache is empty."""
    rows = (
        RecommendationCache.query.filter_by(user_id=user_id)
        .order_by(RecommendationCache.rank.asc())
        .limit(limit)
        .all()
    )
    if not rows:
        # Check if user exists before computing
        return []
    return [row.to_dict() for row in rows]


def get_or_compute_recommendations(user_id: int, limit: int = 24) -> List[Dict[str, object]]:
    cached = get_cached_recommendations(user_id, limit=limit)
    if cached:
        return cached
    return refresh_user_recommendations(user_id, limit=limit)


def get_because_you_watched_shelf(
    user_id: int, limit: int = 12
) -> Tuple[Optional[Dict[str, object]], List[Dict[str, object]]]:
    """Select the user's top-rated anchor movie and return its MapReduce CF neighbors."""
    anchor_rating = (
        Rating.query.filter_by(user_id=user_id)
        .order_by(Rating.rating.desc(), Rating.updated_at.desc())
        .first()
    )
    if anchor_rating is None or anchor_rating.movie is None:
        return None, []

    rated_ids = {
        r.movie_id for r in Rating.query.filter_by(user_id=user_id).with_entities(Rating.movie_id)
    }
    similar = get_similar_movies_with_details(
        anchor_rating.movie_id, limit=limit, exclude_ids=rated_ids
    )
    return anchor_rating.movie.to_dict(), similar


def get_similar_movies_with_details(
    movie_id: int,
    limit: int = 12,
    exclude_ids: Optional[set[int]] = None,
) -> List[Dict[str, object]]:
    """Return similar movies from MapReduce similarities with genre fallback for cold-start items."""
    excluded = set(exclude_ids or set())
    excluded.add(movie_id)

    sim_rows = (
        MovieSimilarity.query.filter_by(movie_id=movie_id)
        .order_by(MovieSimilarity.similarity.desc(), MovieSimilarity.co_rating_count.desc())
        .all()
    )
    ranked_rows = _apply_volume_confidence(sim_rows)

    neighbor_ids = [r.neighbor_id for r, _ in ranked_rows if r.neighbor_id not in excluded][:limit]
    results: List[Dict[str, object]] = []

    if neighbor_ids:
        movies_by_id = {
            m.id: m for m in Movie.query.filter(Movie.id.in_(neighbor_ids)).all()
        }
        source_movie = db.session.get(Movie, movie_id)
        source_title = source_movie.clean_title if source_movie else f"Movie #{movie_id}"
        for row, eff_sim in ranked_rows:
            if row.neighbor_id in excluded:
                continue
            m = movies_by_id.get(row.neighbor_id)
            if not m:
                continue
            sim_pct = int(round(max(0.0, min(1.0, eff_sim)) * 100))
            payload = m.to_dict()
            payload["similarity_score"] = round(float(eff_sim), 4)
            payload["co_rating_count"] = int(row.co_rating_count)
            payload["reason"] = f"Similar to {source_title} ({sim_pct}% collaborative match)"
            results.append(payload)
            if len(results) >= limit:
                return results

    # Cold-start movie fallback: match overlapping genres
    source_movie = db.session.get(Movie, movie_id)
    if source_movie and len(results) < limit:
        seen = excluded | {r["id"] for r in results}
        genres = source_movie.genres_list
        if genres:
            primary_genre = genres[0]
            candidates = (
                Movie.query.filter(Movie.genres.contains(primary_genre))
                .order_by(Movie.popularity_score.desc(), Movie.avg_rating.desc())
                .limit(limit + 25)
                .all()
            )
            for cand in candidates:
                if cand.id in seen:
                    continue
                seen.add(cand.id)
                payload = cand.to_dict()
                payload["similarity_score"] = 0.0
                payload["co_rating_count"] = 0
                payload["reason"] = f"Shares {primary_genre} genre with {source_movie.clean_title}"
                results.append(payload)
                if len(results) >= limit:
                    break

    return results
