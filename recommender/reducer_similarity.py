#!/usr/bin/env python3
"""MapReduce Stage 2 Reducer: Compute significance-weighted cosine similarity.

Input (stdin, sorted by `movie_i|movie_j`):
    `movie_i|movie_j\tprod,sq_i,sq_j,count`

Output (stdout):
    Symmetric directed similarity records:
    `movie_i\tmovie_j,similarity,count`
    `movie_j\tmovie_i,similarity,count`
"""

from __future__ import annotations

import argparse
import math
import sys
from typing import Iterable, TextIO

try:
    from recommender.mapper_pairs import parse_pair_record
except ImportError:
    from mapper_pairs import parse_pair_record


def compute_cosine_similarity(
    prod: float,
    sq_i: float,
    sq_j: float,
    count: int,
    shrinkage: float = 25.0,
) -> float:
    """Compute significance-weighted adjusted cosine similarity in [-1, 1]."""
    if count <= 0 or sq_i <= 1e-12 or sq_j <= 1e-12:
        return 0.0
    denom = math.sqrt(sq_i) * math.sqrt(sq_j)
    if denom <= 1e-12:
        return 0.0
    raw_sim = prod / denom
    # Clamp floating-point drift
    raw_sim = max(-1.0, min(1.0, raw_sim))
    if shrinkage > 0:
        weight = min(float(count), float(shrinkage)) / float(shrinkage)
        return raw_sim * weight
    return raw_sim


def _flush_pair(
    pair_key: str,
    prod: float,
    sq_i: float,
    sq_j: float,
    count: int,
    min_co_ratings: int,
    shrinkage: float,
    min_similarity: float,
    output: TextIO,
) -> int:
    if count < min_co_ratings:
        return 0
    sim = compute_cosine_similarity(prod, sq_i, sq_j, count, shrinkage=shrinkage)
    if sim < min_similarity:
        return 0
    m_i, m_j = pair_key.split("|", 1)
    output.write(f"{m_i}\t{m_j},{sim:.6f},{count}\n")
    output.write(f"{m_j}\t{m_i},{sim:.6f},{count}\n")
    return 2


def reduce_similarity(
    lines: Iterable[str],
    output: TextIO,
    min_co_ratings: int = 5,
    shrinkage: float = 25.0,
    min_similarity: float = 0.05,
) -> int:
    """Aggregate sorted pair stats and emit symmetric similarity edges."""
    current_key: str | None = None
    acc_prod = 0.0
    acc_sq_i = 0.0
    acc_sq_j = 0.0
    acc_count = 0
    emitted = 0

    for line in lines:
        parsed = parse_pair_record(line)
        if parsed is None:
            continue
        pair_key, prod, sq_i, sq_j, count = parsed
        if current_key is not None and pair_key != current_key:
            emitted += _flush_pair(
                current_key,
                acc_prod,
                acc_sq_i,
                acc_sq_j,
                acc_count,
                min_co_ratings,
                shrinkage,
                min_similarity,
                output,
            )
            acc_prod = 0.0
            acc_sq_i = 0.0
            acc_sq_j = 0.0
            acc_count = 0

        current_key = pair_key
        acc_prod += prod
        acc_sq_i += sq_i
        acc_sq_j += sq_j
        acc_count += count

    if current_key is not None and acc_count > 0:
        emitted += _flush_pair(
            current_key,
            acc_prod,
            acc_sq_i,
            acc_sq_j,
            acc_count,
            min_co_ratings,
            shrinkage,
            min_similarity,
            output,
        )

    return emitted


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stage 2 Reducer: Aggregate pair statistics and calculate cosine similarity"
    )
    parser.add_argument("--min-co-ratings", type=int, default=5)
    parser.add_argument("--shrinkage", type=float, default=25.0)
    parser.add_argument("--min-similarity", type=float, default=0.05)
    args = parser.parse_args()
    reduce_similarity(
        sys.stdin,
        sys.stdout,
        min_co_ratings=args.min_co_ratings,
        shrinkage=args.shrinkage,
        min_similarity=args.min_similarity,
    )


if __name__ == "__main__":
    main()
