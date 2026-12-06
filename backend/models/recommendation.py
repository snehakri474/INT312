"""Recommendation cache and MapReduce training run models."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Dict, List

from backend.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RecommendationCache(db.Model):
    __tablename__ = "recommendation_cache"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    movie_id = db.Column(
        db.Integer,
        db.ForeignKey("movies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    predicted_rating = db.Column(db.Float, nullable=False)
    confidence = db.Column(db.Float, nullable=False, default=0.0)
    reason_type = db.Column(db.String(64), nullable=False, default="popular_fallback")
    reason = db.Column(db.String(512), nullable=False, default="")
    driver_movie_id = db.Column(db.Integer, nullable=True)
    driver_movie_title = db.Column(db.String(512), nullable=True)
    driver_user_rating = db.Column(db.Float, nullable=True)
    similarity_score = db.Column(db.Float, nullable=True)
    matching_genres = db.Column(db.Text, nullable=True)
    is_fallback = db.Column(db.Boolean, nullable=False, default=False)
    rank = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime(timezone=True), default=_utcnow, nullable=False)

    user = db.relationship("User", back_populates="recommendations")
    movie = db.relationship("Movie")

    __table_args__ = (
        db.UniqueConstraint("user_id", "movie_id", name="uq_user_rec_movie"),
        db.Index("ix_rec_cache_user_rank", "user_id", "rank"),
    )

    def _genres_list(self) -> List[str]:
        if not self.matching_genres:
            return []
        try:
            val = json.loads(self.matching_genres)
            return val if isinstance(val, list) else []
        except ValueError:
            return []

    def to_dict(self) -> Dict[str, object]:
        return {
            "movie_id": self.movie_id,
            "predicted_rating": round(float(self.predicted_rating), 2),
            "confidence": round(float(self.confidence), 3),
            "reason_type": self.reason_type,
            "reason": self.reason,
            "driver_movie_id": self.driver_movie_id,
            "driver_movie_title": self.driver_movie_title,
            "driver_user_rating": self.driver_user_rating,
            "similarity_score": self.similarity_score,
            "matching_genres": self._genres_list(),
            "is_fallback": bool(self.is_fallback),
            "rank": self.rank,
            "movie": self.movie.to_dict() if self.movie else None,
        }


class ModelRun(db.Model):
    """Records MapReduce training metadata for observability and analytics."""

    __tablename__ = "model_runs"

    id = db.Column(db.Integer, primary_key=True)
    execution_mode = db.Column(db.String(32), nullable=False, default="local_mapreduce")
    ratings_processed = db.Column(db.Integer, nullable=False, default=0)
    movies_indexed = db.Column(db.Integer, nullable=False, default=0)
    similarity_edges = db.Column(db.Integer, nullable=False, default=0)
    elapsed_seconds = db.Column(db.Float, nullable=False, default=0.0)
    notes = db.Column(db.String(512), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=_utcnow, nullable=False)

    def to_dict(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "execution_mode": self.execution_mode,
            "ratings_processed": self.ratings_processed,
            "movies_indexed": self.movies_indexed,
            "similarity_edges": self.similarity_edges,
            "elapsed_seconds": self.elapsed_seconds,
            "notes": self.notes or "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
