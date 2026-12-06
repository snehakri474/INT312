"""User rating submission and history routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.extensions import db
from backend.models.movie import Movie
from backend.models.rating import Rating
from backend.services.recommender_service import refresh_user_recommendations

ratings_bp = Blueprint("ratings", __name__, url_prefix="/api/ratings")


@ratings_bp.post("")
@jwt_required()
def upsert_rating():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    movie_id = data.get("movie_id")
    raw_rating = data.get("rating")

    if movie_id is None or raw_rating is None:
        return jsonify({"error": "movie_id and rating are required."}), 400

    try:
        movie_id_int = int(movie_id)
        rating_val = float(raw_rating)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid movie_id or rating value."}), 400

    if rating_val < 0.5 or rating_val > 5.0:
        return jsonify({"error": "Rating must be between 0.5 and 5.0."}), 400

    movie = db.session.get(Movie, movie_id_int)
    if movie is None:
        return jsonify({"error": "Movie not found."}), 404

    existing = Rating.query.filter_by(user_id=user_id, movie_id=movie_id_int).first()
    if existing:
        existing.rating = rating_val
        record = existing
        status_code = 200
    else:
        record = Rating(user_id=user_id, movie_id=movie_id_int, rating=rating_val)
        db.session.add(record)
        status_code = 201

    db.session.commit()

    # Recompute user recommendation cache immediately so dashboard updates seamlessly
    refresh_user_recommendations(user_id, limit=20)

    return jsonify(
        {
            "message": "Rating saved.",
            "rating": record.to_dict(include_movie=True),
        }
    ), status_code


@ratings_bp.get("/history")
@jwt_required()
def rating_history():
    user_id = int(get_jwt_identity())
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 24, type=int)))

    query = Rating.query.filter_by(user_id=user_id).order_by(Rating.updated_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify(
        {
            "ratings": [r.to_dict(include_movie=True) for r in pagination.items],
            "total": pagination.total,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "pages": pagination.pages,
        }
    )


@ratings_bp.delete("/<int:movie_id>")
@jwt_required()
def delete_rating(movie_id: int):
    user_id = int(get_jwt_identity())
    existing = Rating.query.filter_by(user_id=user_id, movie_id=movie_id).first()
    if existing is None:
        return jsonify({"error": "Rating not found."}), 404

    db.session.delete(existing)
    db.session.commit()
    refresh_user_recommendations(user_id, limit=20)
    return jsonify({"message": "Rating removed."})
