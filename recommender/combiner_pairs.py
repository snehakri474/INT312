#!/usr/bin/env python3
"""MapReduce Stage 2 Combiner: Partially aggregate pairwise stats before shuffle.

Input (stdin, sorted by `movie_i|movie_j`):
    `movie_i|movie_j\tprod,sq_i,sq_j,count`

Output (stdout):
    `movie_i|movie_j\tsum_prod,sum_sq_i,sum_sq_j,sum_count`
"""

from __future__ import annotations

import sys
from typing import Iterable, TextIO

try:
    from recommender.mapper_pairs import parse_pair_record
except ImportError:
    from mapper_pairs import parse_pair_record


def combine_pairs(lines: Iterable[str], output: TextIO) -> int:
    """Aggregate consecutive identical pair keys into partial sums."""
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
            output.write(
                f"{current_key}\t{acc_prod:.6f},{acc_sq_i:.6f},{acc_sq_j:.6f},{acc_count}\n"
            )
            emitted += 1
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
        output.write(
            f"{current_key}\t{acc_prod:.6f},{acc_sq_i:.6f},{acc_sq_j:.6f},{acc_count}\n"
        )
        emitted += 1

    return emitted


def main() -> None:
    combine_pairs(sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
