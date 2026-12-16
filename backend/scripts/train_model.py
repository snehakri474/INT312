"""Train the MapReduce Item-Based CF Model & Populate SQLite Similarity Index.

Usage:
    python -m backend.scripts.train_model [--top-movies 3000] [--max-rows 0]
    python -m backend.scripts.train_model --hadoop --hadoop-local [--max-rows 500000]
    python -m backend.scripts.train_model --hadoop --dry-run
"""

from __future__ import annotations

import argparse
import glob
import os
import time
from typing import List, Optional, Set

from sqlalchemy import delete

from backend.app import create_app
from backend.extensions import db
from backend.models.movie import Movie, MovieSimilarity
from backend.models.recommendation import ModelRun
from recommender.hadoop_runner import HadoopConfig, HadoopJavaRunner, HadoopStreamingRunner
from recommender.local_runner import LocalMapReduceRunner


def _persist_similarity_files(
    tsv_paths: List[str],
    execution_mode: str,
    ratings_processed: int,
    elapsed_seconds: float,
    notes: str,
) -> ModelRun:
    existing_ids = {r[0] for r in Movie.query.with_entities(Movie.id).all()}
    db.session.execute(delete(MovieSimilarity))
    db.session.commit()

    batch: List[MovieSimilarity] = []
    inserted = 0
    indexed_movies: Set[int] = set()

    for path in tsv_paths:
        with open(path, "r", encoding="utf-8") as fh:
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
        execution_mode=execution_mode,
        ratings_processed=ratings_processed,
        movies_indexed=len(indexed_movies),
        similarity_edges=inserted,
        elapsed_seconds=round(elapsed_seconds, 3),
        notes=notes,
    )
    db.session.add(run)
    db.session.commit()
    print(
        f"[{execution_mode}] Persisted {inserted:,} Top-K similarity edges "
        f"across {len(indexed_movies):,} movies in {elapsed_seconds:.2f}s.",
        flush=True,
    )
    return run


def _get_allowed_movies(top_movies: int) -> Optional[Set[int]]:
    if top_movies <= 0:
        return None
    rows = (
        Movie.query.order_by(Movie.rating_count.desc(), Movie.popularity_score.desc())
        .with_entities(Movie.id)
        .limit(top_movies)
        .all()
    )
    allowed = {r[0] for r in rows}
    print(f"Selected top {len(allowed):,} most-rated movies for similarity indexing.", flush=True)
    return allowed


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
    """Execute the 3-stage local Python MapReduce pipeline and persist Top-K similarities."""
    ratings_csv = os.path.join(dataset_dir, "ratings.csv")
    if not os.path.exists(ratings_csv):
        raise FileNotFoundError(f"ratings.csv not found at {ratings_csv}")

    allowed_movies = _get_allowed_movies(top_movies)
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

    return _persist_similarity_files(
        tsv_paths=[output_tsv],
        execution_mode="local_mapreduce",
        ratings_processed=metrics.stage1_mapped,
        elapsed_seconds=metrics.elapsed_seconds,
        notes=f"top_movies={top_movies}, top_k={top_k}, min_co={min_co_ratings}",
    )


def train_hadoop_streaming(
    dataset_dir: str,
    top_movies: int = 2500,
    max_rows: Optional[int] = 250_000,
    min_co_ratings: int = 5,
    shrinkage: float = 25.0,
    min_similarity: float = 0.05,
    top_k: int = 50,
    max_items_per_user: int = 40,
    local_mode: bool = True,
    skip_db: bool = False,
) -> Optional[ModelRun]:
    """Execute the 3-stage pipeline via Apache Hadoop Streaming and persist results."""
    t0 = time.perf_counter()
    ratings_csv = os.path.join(dataset_dir, "ratings.csv")
    if not os.path.exists(ratings_csv):
        raise FileNotFoundError(f"ratings.csv not found at {ratings_csv}")

    artifacts_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "recommender",
        "artifacts",
    )
    hadoop_out_dir = os.path.join(artifacts_dir, "hadoop_output")
    os.makedirs(hadoop_out_dir, exist_ok=True)

    # In local Hadoop Streaming, slicing to a bounded input file prevents Java PipeMapRed
    # broken-pipe errors from early mapper exit and avoids spawning 20+ splits on 678MB CSV.
    effective_input = ratings_csv
    mapper_max_rows = None if (max_rows is not None and max_rows <= 0) else max_rows
    if local_mode and mapper_max_rows:
        slice_path = os.path.join(artifacts_dir, "hadoop_input_slice.csv")
        written = 0
        with (
            open(ratings_csv, "r", encoding="utf-8") as src,
            open(slice_path, "w", encoding="utf-8", newline="\n") as dst,
        ):
            for idx, line in enumerate(src):
                if idx > mapper_max_rows:
                    break
                dst.write(line)
                written += 1
        effective_input = slice_path
        mapper_max_rows = None
        print(f"Prepared {written - 1:,}-row input slice at {slice_path}.", flush=True)

    allowed = _get_allowed_movies(top_movies)
    allowed_file = None
    if allowed:
        allowed_file = os.path.join(artifacts_dir, "allowed_movies.txt")
        with open(allowed_file, "w", encoding="utf-8", newline="\n") as fh:
            for mid in sorted(allowed):
                fh.write(f"{mid}\n")

    runner = HadoopStreamingRunner(
        HadoopConfig(
            input_path=effective_input if local_mode else os.getenv("HADOOP_INPUT_PATH", "/cinematch/input/ratings.csv"),
            output_base=hadoop_out_dir if local_mode else os.getenv("HADOOP_OUTPUT_PATH", "/cinematch/output"),
            min_co_ratings=min_co_ratings,
            shrinkage=shrinkage,
            min_similarity=min_similarity,
            top_k=top_k,
            max_items_per_user=max_items_per_user,
            local_mode=local_mode,
            allowed_movies_file=allowed_file,
            max_rows=mapper_max_rows,
        )
    )
    runner.execute(dry_run=False)
    elapsed = time.perf_counter() - t0

    part_files = sorted(glob.glob(os.path.join(hadoop_out_dir, "stage3_topk", "part-*")))
    part_files = [p for p in part_files if not p.endswith(".crc")]
    if not part_files:
        raise RuntimeError("Hadoop Streaming finished but produced no stage3_topk/part-* output files.")

    if skip_db:
        edge_count = sum(1 for p in part_files for _ in open(p, encoding="utf-8"))
        print(
            f"[hadoop_streaming] Demo run finished in {elapsed:.2f}s ({edge_count:,} edges in {part_files[0]}); DB untouched (--skip-db).",
            flush=True,
        )
        return None

    return _persist_similarity_files(
        tsv_paths=part_files,
        execution_mode="hadoop_streaming",
        ratings_processed=max_rows or 0,
        elapsed_seconds=elapsed,
        notes=f"hadoop_local={local_mode}, top_movies={top_movies}, top_k={top_k}",
    )


def train_hadoop_java(
    dataset_dir: str,
    top_movies: int = 2500,
    max_rows: Optional[int] = 250_000,
    min_co_ratings: int = 5,
    shrinkage: float = 25.0,
    min_similarity: float = 0.05,
    top_k: int = 50,
    max_items_per_user: int = 40,
    local_mode: bool = True,
    skip_db: bool = False,
) -> Optional[ModelRun]:
    """Execute the 3-stage native Java Hadoop MapReduce JAR and persist results."""
    t0 = time.perf_counter()
    ratings_csv = os.path.join(dataset_dir, "ratings.csv")
    if not os.path.exists(ratings_csv):
        raise FileNotFoundError(f"ratings.csv not found at {ratings_csv}")

    artifacts_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "recommender",
        "artifacts",
    )
    hadoop_out_dir = os.path.join(artifacts_dir, "hadoop_java_output")
    os.makedirs(hadoop_out_dir, exist_ok=True)

    effective_input = ratings_csv
    capped = None if (max_rows is not None and max_rows <= 0) else max_rows
    if local_mode and capped:
        slice_path = os.path.join(artifacts_dir, "hadoop_input_slice.csv")
        written = 0
        with (
            open(ratings_csv, "r", encoding="utf-8") as src,
            open(slice_path, "w", encoding="utf-8", newline="\n") as dst,
        ):
            for idx, line in enumerate(src):
                if idx > capped:
                    break
                dst.write(line)
                written += 1
        effective_input = slice_path
        print(f"Prepared {written - 1:,}-row input slice at {slice_path}.", flush=True)

    allowed = _get_allowed_movies(top_movies)
    allowed_file = None
    if allowed:
        allowed_file = os.path.join(artifacts_dir, "allowed_movies.txt")
        with open(allowed_file, "w", encoding="utf-8", newline="\n") as fh:
            for mid in sorted(allowed):
                fh.write(f"{mid}\n")

    runner = HadoopJavaRunner(
        HadoopConfig(
            input_path=effective_input if local_mode else os.getenv("HADOOP_INPUT_PATH", "/cinematch/input/ratings.csv"),
            output_base=hadoop_out_dir if local_mode else os.getenv("HADOOP_OUTPUT_PATH", "/cinematch/output"),
            min_co_ratings=min_co_ratings,
            shrinkage=shrinkage,
            min_similarity=min_similarity,
            top_k=top_k,
            max_items_per_user=max_items_per_user,
            local_mode=local_mode,
            allowed_movies_file=allowed_file,
        )
    )
    runner.execute(dry_run=False, auto_build=True)
    elapsed = time.perf_counter() - t0

    part_files = sorted(glob.glob(os.path.join(hadoop_out_dir, "stage3_topk", "part-*")))
    part_files = [p for p in part_files if not p.endswith(".crc")]
    if not part_files:
        raise RuntimeError("Hadoop Java MapReduce finished but produced no stage3_topk/part-* output files.")

    if skip_db:
        edge_count = sum(1 for p in part_files for _ in open(p, encoding="utf-8"))
        print(
            f"[hadoop_java] Demo run finished in {elapsed:.2f}s ({edge_count:,} edges in {part_files[0]}); DB untouched (--skip-db).",
            flush=True,
        )
        return None

    return _persist_similarity_files(
        tsv_paths=part_files,
        execution_mode="hadoop_java",
        ratings_processed=max_rows or 0,
        elapsed_seconds=elapsed,
        notes=f"hadoop_local={local_mode}, top_movies={top_movies}, top_k={top_k}",
    )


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
    parser.add_argument("--hadoop-java", action="store_true", help="Run native Java Hadoop MapReduce JAR")
    parser.add_argument("--hadoop-local", action="store_true", help="Run Hadoop in local standalone mode")
    parser.add_argument("--skip-db", action="store_true", help="Run Hadoop without overwriting SQLite DB")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.hadoop_java:
        if args.dry_run:
            runner = HadoopJavaRunner(
                HadoopConfig(
                    min_co_ratings=args.min_co_ratings,
                    shrinkage=args.shrinkage,
                    min_similarity=args.min_similarity,
                    top_k=args.top_k,
                    max_items_per_user=args.max_items_per_user,
                    local_mode=args.hadoop_local,
                )
            )
            print(f"[Hadoop Java] {runner.execute(dry_run=True)}")
            return

        with app.app_context():
            train_hadoop_java(
                dataset_dir=args.dataset_dir,
                top_movies=args.top_movies,
                max_rows=args.max_rows,
                min_co_ratings=args.min_co_ratings,
                shrinkage=args.shrinkage,
                min_similarity=args.min_similarity,
                top_k=args.top_k,
                max_items_per_user=args.max_items_per_user,
                local_mode=args.hadoop_local,
                skip_db=args.skip_db,
            )
        return

    if args.hadoop:
        if args.dry_run:
            runner = HadoopStreamingRunner(
                HadoopConfig(
                    min_co_ratings=args.min_co_ratings,
                    shrinkage=args.shrinkage,
                    min_similarity=args.min_similarity,
                    top_k=args.top_k,
                    max_items_per_user=args.max_items_per_user,
                    local_mode=args.hadoop_local,
                )
            )
            cmds = runner.execute(dry_run=True)
            for i, cmd in enumerate(cmds, start=1):
                print(f"[Hadoop Job {i}] {cmd}")
            return

        with app.app_context():
            train_hadoop_streaming(
                dataset_dir=args.dataset_dir,
                top_movies=args.top_movies,
                max_rows=args.max_rows,
                min_co_ratings=args.min_co_ratings,
                shrinkage=args.shrinkage,
                min_similarity=args.min_similarity,
                top_k=args.top_k,
                max_items_per_user=args.max_items_per_user,
                local_mode=args.hadoop_local,
                skip_db=args.skip_db,
            )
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
