"""Export a compact gzipped seed snapshot for zero-config cloud deployment.

Usage:
    python -m backend.scripts.export_seed [--max-movies 5000]
"""

from __future__ import annotations

import argparse
import gzip
import json
import os

from backend.app import create_app
from backend.config import BASE_DIR
from backend.models.movie import Movie, MovieSimilarity
from backend.models.recommendation import ModelRun


def export_seed(output_path: str, max_movies: int = 5000) -> None:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    movies = (
        Movie.query.order_by(Movie.rating_count.desc(), Movie.popularity_score.desc())
        .limit(max_movies)
        .all()
    )
    movie_ids = {m.id for m in movies}
    sims = MovieSimilarity.query.filter(
        MovieSimilarity.movie_id.in_(movie_ids),
        MovieSimilarity.neighbor_id.in_(movie_ids),
    ).all()
    latest_run = ModelRun.query.order_by(ModelRun.created_at.desc()).first()

    payload = {
        "movies": [
            {
                "id": m.id,
                "title": m.title,
                "clean_title": m.clean_title,
                "release_year": m.release_year,
                "genres": m.genres,
                "imdb_id": m.imdb_id,
                "tmdb_id": m.tmdb_id,
                "avg_rating": m.avg_rating,
                "rating_count": m.rating_count,
                "popularity_score": m.popularity_score,
                "top_tags": m.top_tags,
            }
            for m in movies
        ],
        "similarities": [
            [s.movie_id, s.neighbor_id, round(float(s.similarity), 6), s.co_rating_count]
            for s in sims
        ],
        "model_run": latest_run.to_dict() if latest_run else None,
    }

    with gzip.open(output_path, "wt", encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"))

    size_kb = round(os.path.getsize(output_path) / 1024.0, 1)
    print(
        f"Exported {len(movies):,} movies and {len(sims):,} similarity edges "
        f"to {output_path} ({size_kb} KB)."
    )


def main() -> None:
    app = create_app()
    parser = argparse.ArgumentParser(description="Export compact cloud seed snapshot")
    parser.add_argument(
        "--output",
        default=os.path.join(BASE_DIR, "backend", "seed_snapshot.json.gz"),
    )
    parser.add_argument("--max-movies", type=int, default=5000)
    args = parser.parse_args()
    with app.app_context():
        export_seed(args.output, max_movies=args.max_movies)


if __name__ == "__main__":
    main()
