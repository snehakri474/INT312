"""Recommendation API routes: personalized, similar movies, and refresh."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.extensions import db
from backend.models.movie import Movie
from backend.models.rating import Rating
from backend.models.watchlist import Watchlist
from backend.services.recommender_service import (
    get_because_you_watched_shelf,
    get_or_compute_recommendations,
    get_similar_movies_with_details,
    refresh_user_recommendations,
)
from backend.services.tmdb_service import enrich_movies_batch

recommendations_bp = Blueprint(
    "recommendations", __name__, url_prefix="/api/recommendations"
)


def _annotate_user_context(items: list[dict], user_id: int) -> list[dict]:
    movie_ids = [
        item.get("movie_id") or (item.get("movie") or {}).get("id")
        for item in items
    ]
    movie_ids = [mid for mid in movie_ids if mid]
    if not movie_ids:
        return items

    watchlist_map = {
        w.movie_id: bool(w.watched)
        for w in Watchlist.query.filter(
            Watchlist.user_id == user_id, Watchlist.movie_id.in_(movie_ids)
        ).all()
    }
    ratings_map = {
        r.movie_id: float(r.rating)
        for r in Rating.query.filter(
            Rating.user_id == user_id, Rating.movie_id.in_(movie_ids)
        ).all()
    }
    for item in items:
        movie_obj = item.get("movie")
        mid = item.get("movie_id") or (movie_obj or {}).get("id")
        if movie_obj and mid:
            movie_obj["in_watchlist"] = mid in watchlist_map
            movie_obj["watched"] = watchlist_map.get(mid, False)
            movie_obj["user_rating"] = ratings_map.get(mid)
    return items


@recommendations_bp.get("/<int:user_id>")
@jwt_required()
def get_user_recommendations(user_id: int):
    current_user_id = int(get_jwt_identity())
    if current_user_id != user_id:
        return jsonify({"error": "Forbidden: cannot access another user's recommendations."}), 403

    limit = min(40, max(1, request.args.get("limit", 20, type=int)))
    recs = get_or_compute_recommendations(user_id, limit=limit)
    _annotate_user_context(recs, user_id)

    anchor_movie, because_items = get_because_you_watched_shelf(user_id, limit=12)

    # Opportunistically enrich top recommendation posters if TMDB configured
    rec_movie_objs = [
        db.session.get(Movie, r["movie_id"])
        for r in recs[:6]
        if r.get("movie_id")
    ]
    enrich_movies_batch([m for m in rec_movie_objs if m is not None], max_fetches=4)

    return jsonify(
        {
            "user_id": user_id,
            "recommendations": recs,
            "because_you_watched": {
                "anchor_movie": anchor_movie,
                "items": because_items,
            },
        }
    )


@recommendations_bp.get("/similar/<int:movie_id>")
def get_similar_movies(movie_id: int):
    movie = db.session.get(Movie, movie_id)
    if movie is None:
        return jsonify({"error": "Movie not found."}), 404

    limit = min(24, max(1, request.args.get("limit", 12, type=int)))
    similar = get_similar_movies_with_details(movie_id, limit=limit)
    return jsonify(
        {
            "movie_id": movie_id,
            "movie_title": movie.clean_title,
            "similar_movies": similar,
        }
    )


@recommendations_bp.post("/refresh")
@jwt_required()
def refresh_recommendations():
    current_user_id = int(get_jwt_identity())
    limit = min(40, max(1, request.args.get("limit", 20, type=int)))
    recs = refresh_user_recommendations(current_user_id, limit=limit)
    _annotate_user_context(recs, current_user_id)
    anchor_movie, because_items = get_because_you_watched_shelf(current_user_id, limit=12)
    return jsonify(
        {
            "message": "Recommendations refreshed using MapReduce item similarities.",
            "recommendations": recs,
            "because_you_watched": {
                "anchor_movie": anchor_movie,
                "items": because_items,
            },
        }
    )
