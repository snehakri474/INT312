"""Movie and item-item similarity models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List

from flask import current_app, has_app_context

from backend.extensions import db


class Movie(db.Model):
    """Stores MovieLens movies using MovieLens movieId as primary identifier."""

    __tablename__ = "movies"

    id = db.Column(db.Integer, primary_key=True, autoincrement=False)
    title = db.Column(db.String(512), nullable=False, index=True)
    clean_title = db.Column(db.String(512), nullable=False, index=True)
    release_year = db.Column(db.Integer, nullable=True, index=True)
    genres = db.Column(db.String(255), nullable=False, default="", index=True)

    imdb_id = db.Column(db.String(32), nullable=True)
    tmdb_id = db.Column(db.Integer, nullable=True, index=True)

    avg_rating = db.Column(db.Float, nullable=False, default=0.0, index=True)
    rating_count = db.Column(db.Integer, nullable=False, default=0, index=True)
    popularity_score = db.Column(db.Float, nullable=False, default=0.0, index=True)

    overview = db.Column(db.Text, nullable=True)
    tagline = db.Column(db.String(512), nullable=True)
    runtime = db.Column(db.Integer, nullable=True)
    top_tags = db.Column(db.String(512), nullable=True)

    poster_path = db.Column(db.String(255), nullable=True)
    backdrop_path = db.Column(db.String(255), nullable=True)
    poster_url = db.Column(db.String(512), nullable=True)
    backdrop_url = db.Column(db.String(512), nullable=True)
    tmdb_synced_at = db.Column(db.DateTime(timezone=True), nullable=True)

    @property
    def genres_list(self) -> List[str]:
        if not self.genres or self.genres == "(no genres listed)":
            return []
        return [g.strip() for g in self.genres.split("|") if g.strip()]

    @property
    def tags_list(self) -> List[str]:
        if not self.top_tags:
            return []
        return [t.strip() for t in self.top_tags.split("|") if t.strip()]

    def synthesized_overview(self) -> str:
        """Build a clean factual overview from MovieLens metadata when TMDB is unavailable."""
        if self.overview:
            return self.overview
        year_part = f"({self.release_year}) " if self.release_year else ""
        genre_part = ", ".join(self.genres_list[:3]) if self.genres_list else "Cinema"
        tags = self.tags_list[:4]
        tag_part = f" Key themes: {', '.join(tags)}." if tags else ""
        if self.rating_count > 0:
            stats_part = (
                f" Rated {self.avg_rating:.2f}★ on average across "
                f"{self.rating_count:,} MovieLens ratings."
            )
        else:
            stats_part = ""
        return f"{self.clean_title} {year_part}is a {genre_part} release in the MovieLens 25M catalog.{tag_part}{stats_part}"

    def to_dict(self, include_details: bool = False) -> Dict[str, object]:
        is_testing = has_app_context() and bool(current_app.config.get("TESTING"))
        fallback_poster = (
            f"https://images.metahub.space/poster/medium/{self.imdb_id}/img"
            if (self.imdb_id and not is_testing)
            else None
        )
        fallback_backdrop = (
            f"https://images.metahub.space/background/medium/{self.imdb_id}/img"
            if (self.imdb_id and not is_testing)
            else None
        )
        data: Dict[str, object] = {
            "id": self.id,
            "movie_id": self.id,
            "title": self.title,
            "clean_title": self.clean_title,
            "release_year": self.release_year,
            "genres": self.genres_list,
            "avg_rating": round(float(self.avg_rating or 0.0), 2),
            "rating_count": int(self.rating_count or 0),
            "popularity_score": round(float(self.popularity_score or 0.0), 3),
            "tmdb_id": self.tmdb_id,
            "imdb_id": self.imdb_id,
            "poster_url": self.poster_url or fallback_poster,
            "backdrop_url": self.backdrop_url or fallback_backdrop,
            "top_tags": self.tags_list,
        }
        if include_details:
            data["overview"] = self.synthesized_overview()
            data["tagline"] = self.tagline or ""
            data["runtime"] = self.runtime
            data["has_tmdb_metadata"] = bool(self.tmdb_synced_at and self.overview)
        return data


class MovieSimilarity(db.Model):
    """Stores Top-K MapReduce item-item cosine similarity edges."""

    __tablename__ = "movie_similarities"

    movie_id = db.Column(
        db.Integer,
        db.ForeignKey("movies.id", ondelete="CASCADE"),
        primary_key=True,
    )
    neighbor_id = db.Column(
        db.Integer,
        db.ForeignKey("movies.id", ondelete="CASCADE"),
        primary_key=True,
    )
    similarity = db.Column(db.Float, nullable=False, index=True)
    co_rating_count = db.Column(db.Integer, nullable=False, default=0)

    __table_args__ = (
        db.Index("ix_movie_sim_lookup", "movie_id", "similarity"),
    )
