"""SQLAlchemy models package."""

from backend.models.movie import Movie, MovieSimilarity
from backend.models.rating import Rating
from backend.models.recommendation import ModelRun, RecommendationCache
from backend.models.user import RevokedToken, User
from backend.models.watchlist import Watchlist

__all__ = [
    "User",
    "RevokedToken",
    "Movie",
    "MovieSimilarity",
    "Rating",
    "Watchlist",
    "RecommendationCache",
    "ModelRun",
]
