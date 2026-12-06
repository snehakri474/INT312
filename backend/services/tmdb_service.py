"""Movie Metadata & Poster Enrichment Service.

Priority 1: TMDB API v3 using MovieLens `links.csv` `tmdb_id` when configured.
Priority 2: Public Cinemeta/Metahub metadata using MovieLens `links.csv` `imdb_id`
            so posters, backdrops, runtime, and synopses work out of the box.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

import requests
from flask import current_app

from backend.extensions import db
from backend.models.movie import Movie

TMDB_API_BASE = "https://api.themoviedb.org/3"
CINEMETA_BASE = "https://v3-cinemeta.strem.io/meta/movie"
CACHE_TTL_DAYS = 14


def tmdb_is_configured() -> bool:
    api_key = current_app.config.get("TMDB_API_KEY", "")
    bearer = current_app.config.get("TMDB_READ_ACCESS_TOKEN", "")
    return bool(api_key or bearer)


def _needs_refresh(movie: Movie) -> bool:
    if movie.tmdb_synced_at is None:
        return True
    synced = movie.tmdb_synced_at
    if synced.tzinfo is None:
        synced = synced.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - synced > timedelta(days=CACHE_TTL_DAYS)


def _enrich_from_cinemeta(movie: Movie) -> bool:
    """Fallback enrichment via IMDb ID when TMDB API key is not configured."""
    if not movie.imdb_id or current_app.config.get("TESTING"):
        return False

    try:
        resp = requests.get(
            f"{CINEMETA_BASE}/{movie.imdb_id}.json",
            timeout=3.5,
        )
        if resp.status_code != 200:
            return False
        meta = resp.json().get("meta") or {}
    except Exception:
        return False

    poster = meta.get("poster")
    if isinstance(poster, str) and poster:
        movie.poster_url = poster.replace("/small/", "/medium/")
    else:
        movie.poster_url = f"https://images.metahub.space/poster/medium/{movie.imdb_id}/img"

    bg = meta.get("background")
    if isinstance(bg, str) and bg:
        movie.backdrop_url = bg
    else:
        movie.backdrop_url = f"https://images.metahub.space/background/medium/{movie.imdb_id}/img"

    desc = meta.get("description")
    if isinstance(desc, str) and desc.strip():
        movie.overview = desc.strip()

    runtime_raw = meta.get("runtime")
    if isinstance(runtime_raw, str):
        m = re.search(r"(\d+)", runtime_raw)
        if m:
            movie.runtime = int(m.group(1))
    elif isinstance(runtime_raw, int) and runtime_raw > 0:
        movie.runtime = runtime_raw

    movie.tmdb_synced_at = datetime.now(timezone.utc)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return False
    return True


def _server_fetch_enabled() -> bool:
    if os.getenv("ENABLE_SERVER_METADATA_FETCH", "").lower() == "false":
        return False
    # PythonAnywhere free accounts block non-whitelisted outbound hosts;
    # browser still loads Metahub poster_url/backdrop_url directly with zero delay.
    if os.getenv("PYTHONANYWHERE_DOMAIN") and not tmdb_is_configured():
        return False
    return True


def enrich_movie_from_tmdb(movie: Movie, force: bool = False) -> bool:
    """Fetch and cache poster, backdrop, and metadata for a Movie.

    Uses TMDB API when configured; falls back to Cinemeta (IMDb ID) otherwise.
    Never raises on API or network failures.
    """
    if current_app.config.get("TESTING") or not _server_fetch_enabled():
        return False
    if not force and not _needs_refresh(movie):
        return False

    if not movie.tmdb_id or not tmdb_is_configured():
        return _enrich_from_cinemeta(movie)

    api_key = current_app.config.get("TMDB_API_KEY", "")
    bearer = current_app.config.get("TMDB_READ_ACCESS_TOKEN", "")
    image_base = current_app.config.get(
        "TMDB_IMAGE_BASE_URL", "https://image.tmdb.org/t/p"
    ).rstrip("/")

    headers = {"Accept": "application/json"}
    params = {}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    elif api_key:
        params["api_key"] = api_key

    try:
        resp = requests.get(
            f"{TMDB_API_BASE}/movie/{movie.tmdb_id}",
            headers=headers,
            params=params,
            timeout=3.5,
        )
        if resp.status_code != 200:
            return _enrich_from_cinemeta(movie)
        payload = resp.json()
    except Exception:
        return _enrich_from_cinemeta(movie)

    poster_path: Optional[str] = payload.get("poster_path")
    backdrop_path: Optional[str] = payload.get("backdrop_path")
    overview: Optional[str] = payload.get("overview")
    tagline: Optional[str] = payload.get("tagline")
    runtime: Optional[int] = payload.get("runtime")

    if poster_path:
        movie.poster_path = poster_path
        movie.poster_url = f"{image_base}/w500{poster_path}"
    if backdrop_path:
        movie.backdrop_path = backdrop_path
        movie.backdrop_url = f"{image_base}/w1280{backdrop_path}"
    if overview:
        movie.overview = overview
    if tagline:
        movie.tagline = tagline
    if isinstance(runtime, int) and runtime > 0:
        movie.runtime = runtime

    movie.tmdb_synced_at = datetime.now(timezone.utc)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return False
    return True


def enrich_movies_batch(movies: Iterable[Movie], max_fetches: int = 8) -> int:
    """Opportunistically enrich a small batch of displayed movies with cached metadata."""
    if current_app.config.get("TESTING"):
        return 0
    updated = 0
    for movie in movies:
        if updated >= max_fetches:
            break
        if _needs_refresh(movie) and enrich_movie_from_tmdb(movie):
            updated += 1
    return updated
