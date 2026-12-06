#!/usr/bin/env python3
"""MapReduce Stage 1 Reducer: Group ratings by user, center by user mean, emit movie pairs.

Input (stdin, sorted by userId):
    `userId\tmovieId,rating`

Output (stdout):
    `movie_i|movie_j\tprod,sq_i,sq_j,1`
    where movie_i < movie_j and ratings are user-mean-centered:
    c_i = r_{u,i} - mean_u, prod = c_i * c_j, sq_i = c_i^2, sq_j = c_j^2.
"""

from __future__ import annotations

import argparse
import sys
from typing import Dict, Iterable, List, TextIO, Tuple


def _emit_user_pairs(
    user_ratings: Dict[int, float],
    output: TextIO,
    max_items_per_user: int = 250,
) -> int:
    """Compute user-mean-centered ratings and emit canonical (i < j) co-rating contributions."""
    n = len(user_ratings)
    if n < 2:
        return 0

    user_mean = sum(user_ratings.values()) / float(n)
    centered: List[Tuple[int, float]] = [
        (movie_id, rating - user_mean) for movie_id, rating in user_ratings.items()
    ]

    # Bound combinatorial explosion for ultra-prolific raters while staying deterministic.
    if max_items_per_user > 0 and len(centered) > max_items_per_user:
        centered.sort(key=lambda item: (-abs(item[1]), item[0]))
        centered = centered[:max_items_per_user]

    # Canonical ascending movieId ordering guarantees movie_i < movie_j.
    centered.sort(key=lambda item: item[0])

    # Skip users with zero rating variance (all centered values == 0).
    if all(abs(c) < 1e-12 for _, c in centered):
        return 0

    emitted = 0
    length = len(centered)
    for idx_i in range(length):
        m_i, c_i = centered[idx_i]
        sq_i = c_i * c_i
        for idx_j in range(idx_i + 1, length):
            m_j, c_j = centered[idx_j]
            prod = c_i * c_j
            sq_j = c_j * c_j
            if sq_i == 0.0 and sq_j == 0.0:
                continue
            output.write(f"{m_i}|{m_j}\t{prod:.6f},{sq_i:.6f},{sq_j:.6f},1\n")
            emitted += 1
    return emitted


def reduce_user_pairs(
    lines: Iterable[str],
    output: TextIO,
    max_items_per_user: int = 250,
) -> int:
    """Stream sorted `userId\\tmovieId,rating` lines and emit pairwise contributions."""
    current_user: str | None = None
    user_ratings: Dict[int, float] = {}
    total_emitted = 0

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        tab_idx = stripped.find("\t")
        if tab_idx <= 0:
            continue
        user_key = stripped[:tab_idx]
        value = stripped[tab_idx + 1 :]
        parts = value.split(",")
        if len(parts) != 2:
            continue
        try:
            movie_id = int(parts[0])
            rating = float(parts[1])
        except ValueError:
            continue

        if current_user is not None and user_key != current_user:
            total_emitted += _emit_user_pairs(
                user_ratings, output, max_items_per_user=max_items_per_user
            )
            user_ratings.clear()

        current_user = user_key
        user_ratings[movie_id] = rating

    if current_user is not None and user_ratings:
        total_emitted += _emit_user_pairs(
            user_ratings, output, max_items_per_user=max_items_per_user
        )

    return total_emitted


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stage 1 Reducer: Mean-center per user and emit movie pairs"
    )
    parser.add_argument(
        "--max-items-per-user",
        type=int,
        default=250,
        help="Max rated items per user for pairwise emission (0 for unlimited)",
    )
    args = parser.parse_args()
    reduce_user_pairs(sys.stdin, sys.stdout, max_items_per_user=args.max_items_per_user)


if __name__ == "__main__":
    main()
