#!/usr/bin/env python3
"""MapReduce Stage 3 Reducer: Retain Top-K most similar neighbors per movie.

Input (stdin, sorted by `movie_id`):
    `movie_id\tneighbor_id,similarity,count`

Output (stdout):
    `movie_id\tneighbor_id,similarity,count` (at most K neighbors per movie)
"""

from __future__ import annotations

import argparse
import heapq
import sys
from typing import Iterable, List, TextIO, Tuple

try:
    from recommender.mapper_topk import parse_similarity_edge
except ImportError:
    from mapper_topk import parse_similarity_edge


def _flush_topk(
    movie_id: int,
    neighbors: List[Tuple[float, int, int]],
    top_k: int,
    output: TextIO,
) -> int:
    if not neighbors:
        return 0
    # Deterministic ranking: highest similarity, then highest co-rating count, then lowest neighbor_id
    selected = heapq.nsmallest(
        top_k,
        neighbors,
        key=lambda item: (-item[0], -item[1], item[2]),
    )
    for sim, count, neighbor_id in selected:
        output.write(f"{movie_id}\t{neighbor_id},{sim:.6f},{count}\n")
    return len(selected)


def reduce_topk(lines: Iterable[str], output: TextIO, top_k: int = 50) -> int:
    """Group similarity edges by movie_id and keep only the Top-K neighbors."""
    current_movie: int | None = None
    neighbors: List[Tuple[float, int, int]] = []
    emitted = 0

    for line in lines:
        parsed = parse_similarity_edge(line)
        if parsed is None:
            continue
        movie_id, neighbor_id, sim, count = parsed
        if current_movie is not None and movie_id != current_movie:
            emitted += _flush_topk(current_movie, neighbors, top_k, output)
            neighbors.clear()
        current_movie = movie_id
        neighbors.append((sim, count, neighbor_id))

    if current_movie is not None and neighbors:
        emitted += _flush_topk(current_movie, neighbors, top_k, output)

    return emitted


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stage 3 Reducer: Keep Top-K item neighbors per movie"
    )
    parser.add_argument("--top-k", type=int, default=50)
    args = parser.parse_args()
    reduce_topk(sys.stdin, sys.stdout, top_k=args.top_k)


if __name__ == "__main__":
    main()
