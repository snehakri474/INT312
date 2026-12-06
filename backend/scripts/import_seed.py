"""Import compact gzipped seed snapshot if database movies table is empty.

Usage:
    python -m backend.scripts.import_seed
"""

from __future__ import annotations

import gzip
import json
import os

from backend.app import create_app
from backend.config import BASE_DIR
from backend.extensions import db
from backend.models.movie import Movie, MovieSimilarity
from backend.models.recommendation import ModelRun


def import_seed_if_empty(seed_path: str) -> bool:
    if Movie.query.first() is not None:
        print("Database already populated; skipping seed import.")
        return False
    if not os.path.exists(seed_path):
        print(f"No seed snapshot found at {seed_path}; starting with empty DB.")
        return False

    with gzip.open(seed_path, "rt", encoding="utf-8") as fh:
        payload = json.load(fh)

    movie_objs = [Movie(**m) for m in payload.get("movies", [])]
    for i in range(0, len(movie_objs), 2000):
        db.session.bulk_save_objects(movie_objs[i : i + 2000])
        db.session.commit()

    sim_objs = [
        MovieSimilarity(
            movie_id=row[0],
            neighbor_id=row[1],
            similarity=row[2],
            co_rating_count=row[3],
        )
        for row in payload.get("similarities", [])
    ]
    for i in range(0, len(sim_objs), 5000):
        db.session.bulk_save_objects(sim_objs[i : i + 5000])
        db.session.commit()

    run_data = payload.get("model_run")
    if run_data:
        db.session.add(
            ModelRun(
                execution_mode=run_data.get("execution_mode", "local_mapreduce"),
                ratings_processed=run_data.get("ratings_processed", 0),
                movies_indexed=run_data.get("movies_indexed", 0),
                similarity_edges=run_data.get("similarity_edges", len(sim_objs)),
                elapsed_seconds=run_data.get("elapsed_seconds", 0.0),
                notes=run_data.get("notes", "seeded_snapshot"),
            )
        )
        db.session.commit()

    print(
        f"Seeded {len(movie_objs):,} movies and {len(sim_objs):,} similarity edges."
    )
    return True


def main() -> None:
    app = create_app()
    seed_path = os.path.join(BASE_DIR, "backend", "seed_snapshot.json.gz")
    with app.app_context():
        import_seed_if_empty(seed_path)


if __name__ == "__main__":
    main()
