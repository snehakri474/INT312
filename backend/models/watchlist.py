"""Watchlist model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict

from backend.extensions import db


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Watchlist(db.Model):
    __tablename__ = "watchlists"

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
    watched = db.Column(db.Boolean, nullable=False, default=False)
    watched_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=_utcnow, nullable=False)

    user = db.relationship("User", back_populates="watchlist_items")
    movie = db.relationship("Movie")

    __table_args__ = (
        db.UniqueConstraint("user_id", "movie_id", name="uq_user_movie_watchlist"),
    )

    def to_dict(self, include_movie: bool = True) -> Dict[str, object]:
        payload: Dict[str, object] = {
            "id": self.id,
            "user_id": self.user_id,
            "movie_id": self.movie_id,
            "watched": bool(self.watched),
            "watched_at": self.watched_at.isoformat() if self.watched_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_movie and self.movie is not None:
            payload["movie"] = self.movie.to_dict()
        return payload
