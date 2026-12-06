"""Stream MovieLens 25M CSV files into SQLite without loading large CSVs into RAM.

Usage:
    python -m backend.scripts.preprocess_movielens [--dataset-dir PATH] [--skip-genome]
"""

from __future__ import annotations

import argparse
import csv
import heapq
import math
import os
import re
import time
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from sqlalchemy import delete

from backend.app import create_app
from backend.extensions import db
from backend.models.movie import Movie

YEAR_PATTERN = re.compile(r"\((\d{4})\)\s*$")
ARTICLE_PATTERN = re.compile(r"^(.*),\s+(The|A|An)$", re.IGNORECASE)


def parse_title_and_year(raw_title: str) -> Tuple[str, Optional[int]]:
    """Extract release year and normalize trailing articles like 'Matrix, The (1999)'."""
    title = raw_title.strip()
    year: Optional[int] = None
    match = YEAR_PATTERN.search(title)
    if match:
        y = int(match.group(1))
        if 1880 <= y <= 2035:
            year = y
        title = title[: match.start()].strip()

    art_match = ARTICLE_PATTERN.match(title)
    if art_match:
        base, article = art_match.group(1).strip(), art_match.group(2).strip()
        title = f"{article} {base}"
    return title, year


def _load_links(links_path: str) -> Dict[int, Tuple[Optional[str], Optional[int]]]:
    links: Dict[int, Tuple[Optional[str], Optional[int]]] = {}
    if not os.path.exists(links_path):
        return links
    with open(links_path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            try:
                mid = int(row["movieId"])
            except (KeyError, ValueError, TypeError):
                continue
            imdb_raw = (row.get("imdbId") or "").strip()
            imdb_id = f"tt{imdb_raw.zfill(7)}" if imdb_raw.isdigit() else None
            tmdb_raw = (row.get("tmdbId") or "").strip()
            tmdb_id = int(tmdb_raw) if tmdb_raw.isdigit() else None
            links[mid] = (imdb_id, tmdb_id)
    return links


def _stream_rating_stats(ratings_path: str) -> Tuple[Dict[int, int], Dict[int, float]]:
    """Single-pass streaming accumulation of per-movie rating counts and sums."""
    counts: Dict[int, int] = defaultdict(int)
    sums: Dict[int, float] = defaultdict(float)
    with open(ratings_path, "r", encoding="utf-8") as fh:
        header = fh.readline()
        if not header.lower().startswith("userid"):
            fh.seek(0)
        for line in fh:
            parts = line.split(",")
            if len(parts) < 3:
                continue
            try:
                mid = int(parts[1])
                rating = float(parts[2])
            except ValueError:
                continue
            counts[mid] += 1
            sums[mid] += rating
    return counts, sums


def _stream_top_genome_tags(
    genome_tags_path: str,
    genome_scores_path: str,
    top_n: int = 4,
    min_relevance: float = 0.65,
) -> Dict[int, str]:
    """Extract top genome tags per movie with bounded per-movie heaps."""
    if not (os.path.exists(genome_tags_path) and os.path.exists(genome_scores_path)):
        return {}

    tag_names: Dict[int, str] = {}
    with open(genome_tags_path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            try:
                tag_names[int(row["tagId"])] = row["tag"].strip()
            except (KeyError, ValueError):
                continue

    heaps: Dict[int, List[Tuple[float, str]]] = defaultdict(list)
    with open(genome_scores_path, "r", encoding="utf-8") as fh:
        header = fh.readline()
        if not header.lower().startswith("movieid"):
            fh.seek(0)
        for line in fh:
            parts = line.strip().split(",")
            if len(parts) != 3:
                continue
            try:
                mid = int(parts[0])
                tid = int(parts[1])
                rel = float(parts[2])
            except ValueError:
                continue
            if rel < min_relevance:
                continue
            tname = tag_names.get(tid)
            if not tname:
                continue
            h = heaps[mid]
            if len(h) < top_n:
                heapq.heappush(h, (rel, tname))
            elif rel > h[0][0]:
                heapq.heapreplace(h, (rel, tname))

    result: Dict[int, str] = {}
    for mid, h in heaps.items():
        ordered = sorted(h, key=lambda x: -x[0])
        result[mid] = "|".join(t for _, t in ordered)
    return result


def preprocess_dataset(
    dataset_dir: str,
    skip_genome: bool = False,
    min_rating_count: int = 0,
    batch_size: int = 2500,
) -> int:
    """Import MovieLens movies, links, aggregated rating stats, and genome tags into SQLite."""
    t0 = time.perf_counter()
    movies_path = os.path.join(dataset_dir, "movies.csv")
    links_path = os.path.join(dataset_dir, "links.csv")
    ratings_path = os.path.join(dataset_dir, "ratings.csv")
    genome_tags_path = os.path.join(dataset_dir, "genome-tags.csv")
    genome_scores_path = os.path.join(dataset_dir, "genome-scores.csv")

    if not os.path.exists(movies_path):
        raise FileNotFoundError(f"movies.csv not found in {dataset_dir}")

    print(f"[1/4] Loading links from {links_path}...")
    links = _load_links(links_path)

    print(f"[2/4] Streaming rating statistics from {ratings_path}...")
    counts, sums = _stream_rating_stats(ratings_path) if os.path.exists(ratings_path) else ({}, {})
    total_ratings = sum(counts.values())
    global_mean = (sum(sums.values()) / total_ratings) if total_ratings > 0 else 3.5

    if skip_genome:
        print("[3/4] Skipping genome-scores.csv as requested.")
        top_tags = {}
    else:
        print(f"[3/4] Streaming top genome tags from {genome_scores_path}...")
        top_tags = _stream_top_genome_tags(genome_tags_path, genome_scores_path)

    print(f"[4/4] Importing movies from {movies_path} into database...")
    # Preserve existing TMDB cached fields if re-running preprocessing
    existing_tmdb: Dict[int, Tuple[Optional[str], Optional[str], Optional[str], Optional[str], Optional[str], Optional[int], object]] = {}
    for m in Movie.query.filter(Movie.tmdb_synced_at.isnot(None)).all():
        existing_tmdb[m.id] = (
            m.overview,
            m.tagline,
            m.poster_path,
            m.backdrop_path,
            m.poster_url,
            m.backdrop_url,
            m.runtime,
            m.tmdb_synced_at,
        )

    db.session.execute(delete(Movie))
    db.session.commit()

    buffer: List[Movie] = []
    inserted = 0
    m_prior = 200.0

    with open(movies_path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            try:
                mid = int(row["movieId"])
            except (KeyError, ValueError):
                continue
            v = counts.get(mid, 0)
            if v < min_rating_count:
                continue

            raw_title = (row.get("title") or "").strip()
            clean_title, year = parse_title_and_year(raw_title)
            genres = (row.get("genres") or "").strip()
            imdb_id, tmdb_id = links.get(mid, (None, None))
            avg_r = (sums[mid] / v) if v > 0 else 0.0
            bayesian = ((v / (v + m_prior)) * avg_r + (m_prior / (v + m_prior)) * global_mean) if v > 0 else 0.0
            pop_score = (bayesian + 0.35 * math.log1p(v)) if v > 0 else 0.0

            cached = existing_tmdb.get(mid)
            movie = Movie(
                id=mid,
                title=raw_title,
                clean_title=clean_title or raw_title,
                release_year=year,
                genres=genres,
                imdb_id=imdb_id,
                tmdb_id=tmdb_id,
                avg_rating=round(avg_r, 4),
                rating_count=v,
                popularity_score=round(pop_score, 4),
                top_tags=top_tags.get(mid),
                overview=cached[0] if cached else None,
                tagline=cached[1] if cached else None,
                poster_path=cached[2] if cached else None,
                backdrop_path=cached[3] if cached else None,
                poster_url=cached[4] if cached else None,
                backdrop_url=cached[5] if cached else None,
                runtime=cached[6] if cached else None,
                tmdb_synced_at=cached[7] if cached else None,
            )
            buffer.append(movie)
            if len(buffer) >= batch_size:
                db.session.bulk_save_objects(buffer)
                db.session.commit()
                inserted += len(buffer)
                buffer.clear()

    if buffer:
        db.session.bulk_save_objects(buffer)
        db.session.commit()
        inserted += len(buffer)

    elapsed = round(time.perf_counter() - t0, 2)
    print(f"Done! Imported {inserted:,} movies ({total_ratings:,} ratings summarized) in {elapsed}s.")
    return inserted


def main() -> None:
    app = create_app()
    parser = argparse.ArgumentParser(description="Preprocess MovieLens 25M into SQLite")
    parser.add_argument(
        "--dataset-dir",
        default=app.config["MOVIELENS_DATASET_PATH"],
        help="Path to MovieLens 25M CSV directory",
    )
    parser.add_argument("--skip-genome", action="store_true")
    parser.add_argument("--min-rating-count", type=int, default=0)
    args = parser.parse_args()

    with app.app_context():
        preprocess_dataset(
            dataset_dir=args.dataset_dir,
            skip_genome=args.skip_genome,
            min_rating_count=args.min_rating_count,
        )


if __name__ == "__main__":
    main()
