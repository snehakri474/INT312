"""Watchlist routes: list, add, mark watched, remove."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.extensions import db
from backend.models.movie import Movie
from backend.models.watchlist import Watchlist

watchlist_bp = Blueprint("watchlist", __name__, url_prefix="/api/watchlist")


@watchlist_bp.get("")
@jwt_required()
def get_watchlist():
    user_id = int(get_jwt_identity())
    items = (
        Watchlist.query.filter_by(user_id=user_id)
        .order_by(Watchlist.created_at.desc())
        .all()
    )
    total = len(items)
    watched_count = sum(1 for item in items if item.watched)
    return jsonify(
        {
            "watchlist": [item.to_dict(include_movie=True) for item in items],
            "stats": {
                "total": total,
                "watched": watched_count,
                "unwatched": total - watched_count,
            },
        }
    )


@watchlist_bp.post("")
@jwt_required()
def add_to_watchlist():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    movie_id = data.get("movie_id")
    if movie_id is None:
        return jsonify({"error": "movie_id is required."}), 400

    try:
        movie_id_int = int(movie_id)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid movie_id."}), 400

    movie = db.session.get(Movie, movie_id_int)
    if movie is None:
        return jsonify({"error": "Movie not found."}), 404

    watched_flag = bool(data.get("watched", False))
    existing = Watchlist.query.filter_by(user_id=user_id, movie_id=movie_id_int).first()
    if existing:
        if "watched" in data:
            existing.watched = watched_flag
            existing.watched_at = datetime.now(timezone.utc) if watched_flag else None
            db.session.commit()
        return jsonify({"message": "Watchlist updated.", "item": existing.to_dict()}), 200

    item = Watchlist(
        user_id=user_id,
        movie_id=movie_id_int,
        watched=watched_flag,
        watched_at=datetime.now(timezone.utc) if watched_flag else None,
    )
    db.session.add(item)
    db.session.commit()
    return jsonify({"message": "Added to watchlist.", "item": item.to_dict()}), 201


@watchlist_bp.patch("/<int:movie_id>")
@jwt_required()
def update_watchlist_item(movie_id: int):
    user_id = int(get_jwt_identity())
    item = Watchlist.query.filter_by(user_id=user_id, movie_id=movie_id).first()
    if item is None:
        return jsonify({"error": "Movie is not in your watchlist."}), 404

    data = request.get_json(silent=True) or {}
    watched = bool(data.get("watched", not item.watched))
    item.watched = watched
    item.watched_at = datetime.now(timezone.utc) if watched else None
    db.session.commit()
    return jsonify({"message": "Watchlist item updated.", "item": item.to_dict()})


@watchlist_bp.delete("/<int:movie_id>")
@jwt_required()
def remove_from_watchlist(movie_id: int):
    user_id = int(get_jwt_identity())
    item = Watchlist.query.filter_by(user_id=user_id, movie_id=movie_id).first()
    if item is None:
        return jsonify({"error": "Movie is not in your watchlist."}), 404

    db.session.delete(item)
    db.session.commit()
    return jsonify({"message": "Removed from watchlist."})
