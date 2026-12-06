#!/usr/bin/env python3
"""MapReduce Stage 3 Mapper: Pass item-neighbor similarity edges for Top-K grouping.

Input (stdin):
    `movie_id\tneighbor_id,similarity,count`

Output (stdout):
    `movie_id\tneighbor_id,similarity,count`
"""

from __future__ import annotations

import sys
from typing import Iterable, Optional, TextIO, Tuple


def parse_similarity_edge(line: str) -> Optional[Tuple[int, int, float, int]]:
    """Parse `movie_id\\tneighbor_id,similarity,count`."""
    stripped = line.strip()
    if not stripped:
        return None
    tab_idx = stripped.find("\t")
    if tab_idx <= 0:
        return None
    key_str = stripped[:tab_idx]
    val_parts = stripped[tab_idx + 1 :].split(",")
    if len(val_parts) != 3:
        return None
    try:
        movie_id = int(key_str)
        neighbor_id = int(val_parts[0])
        similarity = float(val_parts[1])
        count = int(val_parts[2])
    except ValueError:
        return None
    if movie_id <= 0 or neighbor_id <= 0 or movie_id == neighbor_id:
        return None
    return movie_id, neighbor_id, similarity, count


def map_topk(lines: Iterable[str], output: TextIO) -> int:
    """Validate and forward item similarity edges."""
    emitted = 0
    for line in lines:
        parsed = parse_similarity_edge(line)
        if parsed is None:
            continue
        movie_id, neighbor_id, sim, count = parsed
        output.write(f"{movie_id}\t{neighbor_id},{sim:.6f},{count}\n")
        emitted += 1
    return emitted


def main() -> None:
    map_topk(sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
