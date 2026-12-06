"""Train the MapReduce Item-Based CF Model & Populate SQLite Similarity Index.

Usage:
    python -m backend.scripts.train_model [--top-movies 3000] [--max-rows 3000000]
    python -m backend.scripts.train_model --hadoop --dry-run
"""

from __future__ import annotations

import argparse
import os
from typing import List, Optional, Set

from sqlalchemy import delete

from backend.app import create_app
from backend.extensions import db
from backend.models.movie import Movie, MovieSimilarity
from backend.models.recommendation import ModelRun
from recommender.hadoop_runner import HadoopConfig, HadoopStreamingRunner
from recommender.local_runner import LocalMapReduceRunner


def train_local_mapreduce(
    dataset_dir: str,
    top_movies: int = 2500,
    max_rows: Optional[int] = 750_000,
    min_co_ratings: int = 5,
    shrinkage: float = 25.0,
    min_similarity: float = 0.05,
    top_k: int = 50,
    max_items_per_user: int = 50,
) -> ModelRun:
    """Execute the 3-stage local MapReduce pipeline and persist Top-K similarities."""
    ratings_csv = os.path.join(dataset_dir, "ratings.csv")
    if not os.path.exists(ratings_csv):
        raise FileNotFoundError(f"ratings.csv not found at {ratings_csv}")

    allowed_movies: Optional[Set[int]] = None
    if top_movies > 0:
        rows = (
            Movie.query.order_by(Movie.rating_count.desc(), Movie.popularity_score.desc())
            .with_entities(Movie.id)
            .limit(top_movies)
            .all()
        )
        allowed_movies = {r[0] for r in rows}
        print(f"Selected top {len(allowed_movies):,} most-rated movies for similarity indexing.")

    artifacts_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "recommender",
        "artifacts",
    )
    os.makedirs(artifacts_dir, exist_ok=True)
    output_tsv = os.path.join(artifacts_dir, "item_similarities_topk.tsv")

    runner = LocalMapReduceRunner(
        min_co_ratings=min_co_ratings,
        shrinkage=shrinkage,
        min_similarity=min_similarity,
        top_k=top_k,
        max_items_per_user=max_items_per_user,
        chunk_lines=500_000,
    )
    print(f"Running MapReduce collaborative filtering on {ratings_csv}...", flush=True)
    metrics = runner.run(
        ratings_csv_path=ratings_csv,
        output_tsv_path=output_tsv,
        allowed_movies=allowed_movies,
        max_rows=None if (max_rows is not None and max_rows <= 0) else max_rows,
    )
    print(
        f"MapReduce complete in {metrics.elapsed_seconds}s: "
        f"mapped={metrics.stage1_mapped:,}, pairs={metrics.stage1_reduced_pairs:,}, "
        f"topk_edges={metrics.stage3_topk_edges:,}",
        flush=True,
    )

    # Import Top-K similarity edges into SQLite in batches
    existing_ids = {r[0] for r in Movie.query.with_entities(Movie.id).all()}
    db.session.execute(delete(MovieSimilarity))
    db.session.commit()

    batch: List[MovieSimilarity] = []
    inserted = 0
    indexed_movies: Set[int] = set()
    with open(output_tsv, "r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            movie_str, rest = stripped.split("\t", 1)
            nbr_str, sim_str, cnt_str = rest.split(",")
            mid = int(movie_str)
            nid = int(nbr_str)
            if mid not in existing_ids or nid not in existing_ids:
                continue
            indexed_movies.add(mid)
            batch.append(
                MovieSimilarity(
                    movie_id=mid,
                    neighbor_id=nid,
                    similarity=float(sim_str),
                    co_rating_count=int(cnt_str),
                )
            )
            if len(batch) >= 5000:
                db.session.bulk_save_objects(batch)
                db.session.commit()
                inserted += len(batch)
                batch.clear()

    if batch:
        db.session.bulk_save_objects(batch)
        db.session.commit()
        inserted += len(batch)

    run = ModelRun(
        execution_mode="local_mapreduce",
        ratings_processed=metrics.stage1_mapped,
        movies_indexed=len(indexed_movies),
        similarity_edges=inserted,
        elapsed_seconds=metrics.elapsed_seconds,
        notes=f"top_movies={top_movies}, top_k={top_k}, min_co={min_co_ratings}",
    )
    db.session.add(run)
    db.session.commit()
    print(f"Persisted {inserted:,} Top-K similarity edges across {len(indexed_movies):,} movies.")
    return run


def main() -> None:
    app = create_app()
    parser = argparse.ArgumentParser(description="Train CineMatch MapReduce model")
    parser.add_argument("--dataset-dir", default=app.config["MOVIELENS_DATASET_PATH"])
    parser.add_argument("--top-movies", type=int, default=2500)
    parser.add_argument("--max-rows", type=int, default=750_000)
    parser.add_argument("--max-items-per-user", type=int, default=50)
    parser.add_argument("--min-co-ratings", type=int, default=app.config["RECOMMENDER_MIN_CO_RATINGS"])
    parser.add_argument("--shrinkage", type=float, default=app.config["RECOMMENDER_SHRINKAGE"])
    parser.add_argument("--min-similarity", type=float, default=app.config["RECOMMENDER_MIN_SIMILARITY"])
    parser.add_argument("--top-k", type=int, default=app.config["RECOMMENDER_TOP_K"])
    parser.add_argument("--hadoop", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.hadoop:
        runner = HadoopStreamingRunner(
            HadoopConfig(
                min_co_ratings=args.min_co_ratings,
                shrinkage=args.shrinkage,
                min_similarity=args.min_similarity,
                top_k=args.top_k,
            )
        )
        cmds = runner.execute(dry_run=args.dry_run)
        for i, cmd in enumerate(cmds, start=1):
            print(f"[Hadoop Job {i}] {cmd}")
        return

    with app.app_context():
        train_local_mapreduce(
            dataset_dir=args.dataset_dir,
            top_movies=args.top_movies,
            max_rows=args.max_rows,
            min_co_ratings=args.min_co_ratings,
            shrinkage=args.shrinkage,
            min_similarity=args.min_similarity,
            top_k=args.top_k,
            max_items_per_user=args.max_items_per_user,
        )


if __name__ == "__main__":
    main()
