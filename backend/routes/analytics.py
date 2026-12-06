"""User & Recommendation Analytics routes for Recharts visualizations."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import func

from backend.extensions import db
from backend.models.movie import Movie, MovieSimilarity
from backend.models.rating import Rating
from backend.models.recommendation import ModelRun, RecommendationCache
from backend.models.watchlist import Watchlist

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")


@analytics_bp.get("/overview")
@jwt_required()
def analytics_overview():
    user_id = int(get_jwt_identity())

    user_ratings = Rating.query.filter_by(user_id=user_id).all()
    total_rated = len(user_ratings)
    avg_rating_given = (
        round(sum(r.rating for r in user_ratings) / total_rated, 2)
        if total_rated
        else 0.0
    )

    watchlist_total = Watchlist.query.filter_by(user_id=user_id).count()
    watchlist_watched = Watchlist.query.filter_by(user_id=user_id, watched=True).count()

    # Determine user's top favorite genre weighted by rating
    genre_scores: Dict[str, List[float]] = defaultdict(list)
    for r in user_ratings:
        if r.movie:
            for g in r.movie.genres_list:
                genre_scores[g].append(float(r.rating))

    favorite_genres = sorted(
        (
            {
                "genre": g,
                "count": len(vals),
                "avg_rating": round(sum(vals) / len(vals), 2),
            }
            for g, vals in genre_scores.items()
        ),
        key=lambda x: (-x["count"], -x["avg_rating"], x["genre"]),
    )

    recs = RecommendationCache.query.filter_by(user_id=user_id).all()
    cf_recs = [r for r in recs if not r.is_fallback]
    avg_pred = (
        round(sum(r.predicted_rating for r in recs) / len(recs), 2) if recs else 0.0
    )

    latest_run = ModelRun.query.order_by(ModelRun.created_at.desc()).first()
    total_catalog_movies = db.session.query(func.count(Movie.id)).scalar() or 0
    total_similarity_edges = (
        db.session.query(func.count(MovieSimilarity.movie_id)).scalar() or 0
    )

    return jsonify(
        {
            "user_stats": {
                "total_rated": total_rated,
                "avg_rating_given": avg_rating_given,
                "watchlist_total": int(watchlist_total),
                "watchlist_watched": int(watchlist_watched),
                "watchlist_pending": int(watchlist_total - watchlist_watched),
                "favorite_genre": favorite_genres[0]["genre"] if favorite_genres else None,
                "favorite_genres": favorite_genres[:5],
            },
            "recommendation_stats": {
                "cached_total": len(recs),
                "collaborative_count": len(cf_recs),
                "fallback_count": len(recs) - len(cf_recs),
                "avg_predicted_rating": avg_pred,
            },
            "engine_stats": {
                "catalog_movies": int(total_catalog_movies),
                "similarity_edges": int(total_similarity_edges),
                "latest_run": latest_run.to_dict() if latest_run else None,
            },
        }
    )


@analytics_bp.get("/genres")
@jwt_required()
def analytics_genres():
    user_id = int(get_jwt_identity())
    user_ratings = Rating.query.filter_by(user_id=user_id).all()

    user_genre_map: Dict[str, List[float]] = defaultdict(list)
    for r in user_ratings:
        if r.movie:
            for g in r.movie.genres_list:
                user_genre_map[g].append(float(r.rating))

    user_genres = sorted(
        [
            {
                "genre": genre,
                "count": len(vals),
                "avg_rating": round(sum(vals) / len(vals), 2),
            }
            for genre, vals in user_genre_map.items()
        ],
        key=lambda x: (-x["count"], -x["avg_rating"], x["genre"]),
    )

    # Catalog-wide genre popularity
    catalog_counts: Dict[str, int] = defaultdict(int)
    catalog_rating_sum: Dict[str, float] = defaultdict(float)
    for genres_str, avg_r in Movie.query.with_entities(
        Movie.genres, Movie.avg_rating
    ).all():
        if not genres_str or genres_str == "(no genres listed)":
            continue
        for g in genres_str.split("|"):
            g_clean = g.strip()
            if g_clean and g_clean != "(no genres listed)":
                catalog_counts[g_clean] += 1
                catalog_rating_sum[g_clean] += float(avg_r or 0.0)

    catalog_genres = sorted(
        [
            {
                "genre": g,
                "movie_count": c,
                "avg_rating": round(catalog_rating_sum[g] / c, 2) if c else 0.0,
            }
            for g, c in catalog_counts.items()
        ],
        key=lambda x: (-x["movie_count"], x["genre"]),
    )

    return jsonify(
        {
            "user_genres": user_genres,
            "catalog_genres": catalog_genres[:12],
        }
    )


@analytics_bp.get("/ratings")
@jwt_required()
def analytics_ratings():
    user_id = int(get_jwt_identity())
    user_ratings = (
        Rating.query.filter_by(user_id=user_id)
        .order_by(Rating.updated_at.asc())
        .all()
    )

    # Distribution across standard 0.5..5.0 or 1..5 stars
    bins = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
    counts_by_bin: Dict[float, int] = {b: 0 for b in bins}
    by_date: Dict[str, List[float]] = defaultdict(list)

    trends = []
    for r in user_ratings:
        rounded = round(float(r.rating) * 2) / 2.0
        if rounded in counts_by_bin:
            counts_by_bin[rounded] += 1
        date_key = r.updated_at.strftime("%Y-%m-%d") if r.updated_at else "Unknown"
        by_date[date_key].append(float(r.rating))
        trends.append(
            {
                "movie_title": r.movie.clean_title if r.movie else f"Movie #{r.movie_id}",
                "user_rating": float(r.rating),
                "global_avg": round(float(r.movie.avg_rating), 2) if r.movie else 0.0,
                "date": date_key,
            }
        )

    distribution = [
        {"rating": f"{b:g}★", "score": b, "count": counts_by_bin[b]}
        for b in bins
        if counts_by_bin[b] > 0 or b in {1.0, 2.0, 3.0, 4.0, 5.0}
    ]

    timeline = [
        {
            "date": d,
            "count": len(vals),
            "avg_rating": round(sum(vals) / len(vals), 2),
        }
        for d, vals in sorted(by_date.items())
    ]

    return jsonify(
        {
            "distribution": distribution,
            "timeline": timeline,
            "trends": trends[-20:],
        }
    )
