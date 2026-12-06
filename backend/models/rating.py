"""User rating model with duplicate-prevention constraint."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict

from backend.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Rating(db.Model):
    __tablename__ = "ratings"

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
    rating = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    user = db.relationship("User", back_populates="ratings")
    movie = db.relationship("Movie")

    __table_args__ = (
        db.UniqueConstraint("user_id", "movie_id", name="uq_user_movie_rating"),
        db.CheckConstraint("rating >= 0.5 AND rating <= 5.0", name="ck_rating_range"),
    )

    def to_dict(self, include_movie: bool = True) -> Dict[str, object]:
        payload: Dict[str, object] = {
            "id": self.id,
            "user_id": self.user_id,
            "movie_id": self.movie_id,
            "rating": float(self.rating),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_movie and self.movie is not None:
            payload["movie"] = self.movie.to_dict()
        return payload
