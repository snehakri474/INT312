#!/usr/bin/env python3
"""MapReduce Stage 1 Mapper: Parse raw MovieLens ratings into user-keyed records.

Input (stdin):
    CSV lines of `userId,movieId,rating,timestamp` (header allowed).

Output (stdout):
    Tab-delimited lines of `userId\tmovieId,rating`
"""

from __future__ import annotations

import argparse
import sys
from typing import Iterable, Optional, Set, TextIO


def parse_rating_line(line: str) -> Optional[tuple[int, int, float]]:
    """Parse a single CSV rating line into (user_id, movie_id, rating)."""
    stripped = line.strip()
    if not stripped:
        return None
    parts = stripped.split(",")
    if len(parts) < 3:
        return None
    # Skip CSV header
    if parts[0].lower() == "userid":
        return None
    try:
        user_id = int(parts[0])
        movie_id = int(parts[1])
        rating = float(parts[2])
    except ValueError:
        return None
    if user_id <= 0 or movie_id <= 0 or not (0.0 < rating <= 5.0):
        return None
    return user_id, movie_id, rating


def map_ratings(
    lines: Iterable[str],
    output: TextIO,
    allowed_movies: Optional[Set[int]] = None,
    max_rows: Optional[int] = None,
) -> int:
    """Stream raw rating lines and emit `userId\\tmovieId,rating`."""
    emitted = 0
    for line in lines:
        if max_rows is not None and emitted >= max_rows:
            break
        parsed = parse_rating_line(line)
        if parsed is None:
            continue
        user_id, movie_id, rating = parsed
        if allowed_movies is not None and movie_id not in allowed_movies:
            continue
        output.write(f"{user_id}\t{movie_id},{rating:.4g}\n")
        emitted += 1
    return emitted


def _load_allowed_movies(path: Optional[str]) -> Optional[Set[int]]:
    if not path:
        return None
    allowed: Set[int] = set()
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if s and s.isdigit():
                allowed.add(int(s))
    return allowed


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 1 Mapper: User ratings parser")
    parser.add_argument(
        "--allowed-movies-file",
        default=None,
        help="Optional newline-delimited movieId allowlist file",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="Optional cap on emitted rating rows",
    )
    args = parser.parse_args()
    allowed = _load_allowed_movies(args.allowed_movies_file)
    map_ratings(sys.stdin, sys.stdout, allowed_movies=allowed, max_rows=args.max_rows)


if __name__ == "__main__":
    main()
