"""Movie discovery, search, filtering, and detail routes."""

from __future__ import annotations

from typing import Dict, List, Optional

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import or_

from backend.extensions import db
from backend.models.movie import Movie
from backend.models.rating import Rating
from backend.models.watchlist import Watchlist
from backend.services.tmdb_service import enrich_movie_from_tmdb, enrich_movies_batch

movies_bp = Blueprint("movies", __name__, url_prefix="/api/movies")


def _optional_user_id() -> Optional[int]:
    identity = get_jwt_identity()
    if identity is None:
        return None
    try:
        return int(identity)
    except (TypeError, ValueError):
        return None


def _attach_user_flags(
    movie_dicts: List[Dict[str, object]], user_id: Optional[int]
) -> List[Dict[str, object]]:
    if not user_id or not movie_dicts:
        return movie_dicts
    ids = [m["id"] for m in movie_dicts]
    ratings_map = {
        r.movie_id: float(r.rating)
        for r in Rating.query.filter(
            Rating.user_id == user_id, Rating.movie_id.in_(ids)
        ).all()
    }
    watchlist_map = {
        w.movie_id: bool(w.watched)
        for w in Watchlist.query.filter(
            Watchlist.user_id == user_id, Watchlist.movie_id.in_(ids)
        ).all()
    }
    for item in movie_dicts:
        mid = item["id"]
        item["user_rating"] = ratings_map.get(mid)
        item["in_watchlist"] = mid in watchlist_map
        item["watched"] = watchlist_map.get(mid, False)
    return movie_dicts


def _apply_movie_filters(query):
    q_text = (request.args.get("q") or "").strip()
    genre = (request.args.get("genre") or "").strip()
    year = request.args.get("year", type=int)
    year_min = request.args.get("year_min", type=int)
    year_max = request.args.get("year_max", type=int)
    min_rating = request.args.get("min_rating", type=float)

    if q_text:
        pattern = f"%{q_text}%"
        query = query.filter(
            or_(
                Movie.title.ilike(pattern),
                Movie.clean_title.ilike(pattern),
                Movie.top_tags.ilike(pattern),
            )
        )
    if genre and genre.lower() != "all":
        query = query.filter(Movie.genres.ilike(f"%{genre}%"))
    if year:
        query = query.filter(Movie.release_year == year)
    if year_min:
        query = query.filter(Movie.release_year >= year_min)
    if year_max:
        query = query.filter(Movie.release_year <= year_max)
    if min_rating is not None:
        query = query.filter(Movie.avg_rating >= min_rating)

    sort = (request.args.get("sort") or "popular").lower()
    if sort == "top_rated":
        query = query.filter(Movie.rating_count >= 10).order_by(
            Movie.avg_rating.desc(), Movie.rating_count.desc()
        )
    elif sort == "newest":
        query = query.order_by(
            Movie.release_year.desc().nullslast(), Movie.popularity_score.desc()
        )
    elif sort == "title":
        query = query.order_by(Movie.clean_title.asc())
    elif sort == "most_rated":
        query = query.order_by(Movie.rating_count.desc(), Movie.avg_rating.desc())
    else:
        query = query.order_by(Movie.popularity_score.desc(), Movie.rating_count.desc())

    return query


@movies_bp.get("")
@jwt_required(optional=True)
def list_movies():
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(60, max(1, request.args.get("per_page", 24, type=int)))

    query = _apply_movie_filters(Movie.query)
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    enrich_movies_batch(pagination.items, max_fetches=4)
    user_id = _optional_user_id()
    items = _attach_user_flags([m.to_dict() for m in pagination.items], user_id)

    return jsonify(
        {
            "movies": items,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
        }
    )


@movies_bp.get("/search")
@jwt_required(optional=True)
def search_movies():
    return list_movies()


@movies_bp.get("/genres")
def list_genres():
    rows = Movie.query.with_entities(Movie.genres).all()
    counts: Dict[str, int] = {}
    for (genres_str,) in rows:
        if not genres_str or genres_str == "(no genres listed)":
            continue
        for g in genres_str.split("|"):
            g_clean = g.strip()
            if g_clean and g_clean != "(no genres listed)":
                counts[g_clean] = counts.get(g_clean, 0) + 1

    ranked = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    return jsonify(
        {
            "genres": [
                {"name": name, "count": count} for name, count in ranked
            ]
        }
    )


@movies_bp.get("/landing")
@jwt_required(optional=True)
def landing_showcase():
    """Real MovieLens catalog showcase for Landing Page and Dashboard sections."""
    featured = (
        Movie.query.filter(Movie.rating_count >= 50, Movie.avg_rating >= 3.8)
        .order_by(Movie.popularity_score.desc())
        .limit(6)
        .all()
    )
    if not featured:
        featured = Movie.query.order_by(Movie.popularity_score.desc()).limit(6).all()

    trending = (
        Movie.query.filter(Movie.release_year >= 2005)
        .order_by(Movie.popularity_score.desc(), Movie.rating_count.desc())
        .limit(12)
        .all()
    )
    if len(trending) < 6:
        trending = Movie.query.order_by(Movie.popularity_score.desc()).limit(12).all()

    top_rated = (
        Movie.query.filter(Movie.rating_count >= 25)
        .order_by(Movie.avg_rating.desc(), Movie.rating_count.desc())
        .limit(12)
        .all()
    )
    if not top_rated:
        top_rated = Movie.query.order_by(Movie.avg_rating.desc()).limit(12).all()

    enrich_movies_batch(featured, max_fetches=4)
    user_id = _optional_user_id()

    return jsonify(
        {
            "featured": _attach_user_flags([m.to_dict(include_details=True) for m in featured], user_id),
            "trending": _attach_user_flags([m.to_dict() for m in trending], user_id),
            "top_rated": _attach_user_flags([m.to_dict() for m in top_rated], user_id),
        }
    )


@movies_bp.get("/<int:movie_id>")
@jwt_required(optional=True)
def get_movie_detail(movie_id: int):
    movie = db.session.get(Movie, movie_id)
    if movie is None:
        return jsonify({"error": "Movie not found."}), 404

    enrich_movie_from_tmdb(movie)
    payload = movie.to_dict(include_details=True)

    user_id = _optional_user_id()
    if user_id:
        user_rating = Rating.query.filter_by(user_id=user_id, movie_id=movie_id).first()
        watch = Watchlist.query.filter_by(user_id=user_id, movie_id=movie_id).first()
        payload["user_rating"] = float(user_rating.rating) if user_rating else None
        payload["in_watchlist"] = watch is not None
        payload["watched"] = bool(watch.watched) if watch else False
    else:
        payload["user_rating"] = None
        payload["in_watchlist"] = False
        payload["watched"] = False

    return jsonify({"movie": payload})
