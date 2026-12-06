#!/usr/bin/env python3
"""MapReduce Stage 2 Mapper: Validate and pass pairwise co-rating contributions.

Input (stdin):
    `movie_i|movie_j\tprod,sq_i,sq_j,count`

Output (stdout):
    `movie_i|movie_j\tprod,sq_i,sq_j,count`
"""

from __future__ import annotations

import sys
from typing import Iterable, Optional, TextIO, Tuple


def parse_pair_record(line: str) -> Optional[Tuple[str, float, float, float, int]]:
    """Parse a pairwise contribution record into (pair_key, prod, sq_i, sq_j, count)."""
    stripped = line.strip()
    if not stripped:
        return None
    tab_idx = stripped.find("\t")
    if tab_idx <= 0:
        return None
    pair_key = stripped[:tab_idx]
    if "|" not in pair_key:
        return None
    m_parts = pair_key.split("|")
    if len(m_parts) != 2 or not m_parts[0].isdigit() or not m_parts[1].isdigit():
        return None

    val_parts = stripped[tab_idx + 1 :].split(",")
    if len(val_parts) != 4:
        return None
    try:
        prod = float(val_parts[0])
        sq_i = float(val_parts[1])
        sq_j = float(val_parts[2])
        count = int(val_parts[3])
    except ValueError:
        return None
    if count <= 0:
        return None
    return pair_key, prod, sq_i, sq_j, count


def map_pairs(lines: Iterable[str], output: TextIO) -> int:
    """Validate and forward pairwise records."""
    emitted = 0
    for line in lines:
        parsed = parse_pair_record(line)
        if parsed is None:
            continue
        pair_key, prod, sq_i, sq_j, count = parsed
        output.write(f"{pair_key}\t{prod:.6f},{sq_i:.6f},{sq_j:.6f},{count}\n")
        emitted += 1
    return emitted


def main() -> None:
    map_pairs(sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
