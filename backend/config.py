"""Application configuration for CineMatch Flask backend."""

from __future__ import annotations

import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _default_sqlite_uri() -> str:
    if os.getenv("VERCEL"):
        return "sqlite:////tmp/cinematch.db"
    db_path = os.path.join(BASE_DIR, "backend", "instance", "cinematch.db")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    return f"sqlite:///{db_path.replace(os.sep, '/')}"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "cinematch-dev-secret-key-change-me")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "cinematch-dev-jwt-secret-change-me")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)

    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or _default_sqlite_uri()
    if SQLALCHEMY_DATABASE_URI.startswith("postgres://"):
        SQLALCHEMY_DATABASE_URI = SQLALCHEMY_DATABASE_URI.replace(
            "postgres://", "postgresql://", 1
        )
    if SQLALCHEMY_DATABASE_URI.startswith("sqlite:///") and not os.path.isabs(
        SQLALCHEMY_DATABASE_URI.replace("sqlite:///", "", 1)
    ):
        # Resolve relative sqlite path against backend/instance
        rel_name = SQLALCHEMY_DATABASE_URI.replace("sqlite:///", "", 1)
        abs_path = os.path.join(BASE_DIR, "backend", "instance", rel_name)
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{abs_path.replace(os.sep, '/')}"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"pool_pre_ping": True, "pool_recycle": 300}
        if not SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        else {}
    )

    MOVIELENS_DATASET_PATH = os.getenv(
        "MOVIELENS_DATASET_PATH",
        r"C:\Users\sneha\Downloads\ml-25m\ml-25m",
    )
    TMDB_API_KEY = os.getenv("TMDB_API_KEY", "").strip()
    TMDB_READ_ACCESS_TOKEN = os.getenv("TMDB_READ_ACCESS_TOKEN", "").strip()
    TMDB_IMAGE_BASE_URL = os.getenv("TMDB_IMAGE_BASE_URL", "https://image.tmdb.org/t/p")

    RECOMMENDER_TOP_K = int(os.getenv("RECOMMENDER_TOP_K", "50"))
    RECOMMENDER_MIN_CO_RATINGS = int(os.getenv("RECOMMENDER_MIN_CO_RATINGS", "5"))
    RECOMMENDER_SHRINKAGE = float(os.getenv("RECOMMENDER_SHRINKAGE", "25"))
    RECOMMENDER_MIN_SIMILARITY = float(os.getenv("RECOMMENDER_MIN_SIMILARITY", "0.05"))


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    JWT_SECRET_KEY = "test-jwt-secret-key-at-least-32-bytes"
    SECRET_KEY = "test-secret-key"
    TMDB_API_KEY = ""
    TMDB_READ_ACCESS_TOKEN = ""
