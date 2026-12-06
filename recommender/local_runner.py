"""Local Python MapReduce Orchestrator with Disk-Backed External Merge-Sort Shuffle.

Executes the 3-stage Item-Based Collaborative Filtering MapReduce pipeline locally
without loading intermediate datasets or full rating matrices into RAM:
    Stage 1: mapper_ratings -> External Sort by userId -> reducer_user_pairs
    Stage 2: mapper_pairs -> External Sort + Combiner by pairKey -> reducer_similarity
    Stage 3: mapper_topk -> External Sort by movieId -> reducer_topk
"""

from __future__ import annotations

import heapq
import io
import os
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Set, TextIO, Tuple

from recommender.combiner_pairs import combine_pairs
from recommender.mapper_pairs import map_pairs
from recommender.mapper_ratings import map_ratings
from recommender.mapper_topk import map_topk
from recommender.reducer_similarity import reduce_similarity
from recommender.reducer_topk import reduce_topk
from recommender.reducer_user_pairs import reduce_user_pairs


@dataclass
class MapReduceMetrics:
    """Execution statistics for each MapReduce stage."""

    stage1_mapped: int = 0
    stage1_reduced_pairs: int = 0
    stage2_mapped: int = 0
    stage2_similarity_edges: int = 0
    stage3_mapped: int = 0
    stage3_topk_edges: int = 0
    elapsed_seconds: float = 0.0
    output_path: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _extract_sort_key(line: str) -> str:
    tab = line.find("\t")
    return line[:tab] if tab > 0 else line


def _keyed_lines(fh: TextIO) -> Iterable[Tuple[str, str]]:
    for line in fh:
        tab = line.find("\t")
        yield (line[:tab] if tab > 0 else line, line)


def _combine_pair_chunk_to_file(lines: List[str], out_path: str) -> None:
    """Aggregate identical pair keys in-memory per chunk before writing sorted run."""
    acc: Dict[str, List[float]] = {}
    for line in lines:
        tab = line.find("\t")
        if tab <= 0:
            continue
        key = line[:tab]
        p_str, sqi_str, sqj_str, cnt_str = line[tab + 1 :].split(",")
        prod = float(p_str)
        sq_i = float(sqi_str)
        sq_j = float(sqj_str)
        cnt = int(cnt_str)
        bucket = acc.get(key)
        if bucket is None:
            acc[key] = [prod, sq_i, sq_j, float(cnt)]
        else:
            bucket[0] += prod
            bucket[1] += sq_i
            bucket[2] += sq_j
            bucket[3] += cnt

    with open(out_path, "w", encoding="utf-8", newline="\n") as out_fh:
        for key in sorted(acc.keys()):
            b = acc[key]
            out_fh.write(f"{key}\t{b[0]:.6f},{b[1]:.6f},{b[2]:.6f},{int(b[3])}\n")


def external_shuffle_sort(
    input_path: str,
    output_path: str,
    temp_dir: str,
    chunk_lines: int = 500_000,
    combiner_fn: Optional[Callable[[Iterable[str], TextIO], int]] = None,
) -> None:
    """Sort a tab-delimited Map output file by key using bounded-RAM external merge sort."""
    run_paths: List[str] = []
    buffer: List[str] = []

    def _flush_chunk(lines: List[str], run_idx: int) -> str:
        run_path = os.path.join(temp_dir, f"run_{run_idx}.tsv")
        if combiner_fn is combine_pairs:
            _combine_pair_chunk_to_file(lines, run_path)
            return run_path

        keyed = [(_extract_sort_key(l), l) for l in lines]
        keyed.sort(key=lambda item: item[0])
        sorted_lines = [item[1] for item in keyed]
        if combiner_fn is not None:
            with open(run_path, "w", encoding="utf-8", newline="\n") as out_fh:
                combiner_fn(sorted_lines, out_fh)
        else:
            with open(run_path, "w", encoding="utf-8", newline="\n") as out_fh:
                out_fh.writelines(sorted_lines)
        return run_path

    run_idx = 0
    with open(input_path, "r", encoding="utf-8") as in_fh:
        for line in in_fh:
            if not line.strip():
                continue
            buffer.append(line)
            if len(buffer) >= chunk_lines:
                run_paths.append(_flush_chunk(buffer, run_idx))
                buffer.clear()
                run_idx += 1

    if buffer:
        run_paths.append(_flush_chunk(buffer, run_idx))
        buffer.clear()

    if not run_paths:
        Path(output_path).write_text("", encoding="utf-8")
        return

    if len(run_paths) == 1:
        shutil.move(run_paths[0], output_path)
        return

    open_files: List[TextIO] = []
    try:
        iterators = []
        for path in run_paths:
            fh = open(path, "r", encoding="utf-8")
            open_files.append(fh)
            iterators.append(_keyed_lines(fh))

        merged = (item[1] for item in heapq.merge(*iterators, key=lambda x: x[0]))
        if combiner_fn is not None:
            with open(output_path, "w", encoding="utf-8", newline="\n") as out_fh:
                combiner_fn(merged, out_fh)
        else:
            with open(output_path, "w", encoding="utf-8", newline="\n") as out_fh:
                out_fh.writelines(merged)
    finally:
        for fh in open_files:
            fh.close()
        for path in run_paths:
            if os.path.exists(path):
                os.remove(path)


class LocalMapReduceRunner:
    """Runs the complete 3-job MapReduce Item-CF similarity pipeline locally."""

    def __init__(
        self,
        min_co_ratings: int = 5,
        shrinkage: float = 25.0,
        min_similarity: float = 0.05,
        top_k: int = 50,
        max_items_per_user: int = 250,
        chunk_lines: int = 500_000,
    ) -> None:
        self.min_co_ratings = min_co_ratings
        self.shrinkage = shrinkage
        self.min_similarity = min_similarity
        self.top_k = top_k
        self.max_items_per_user = max_items_per_user
        self.chunk_lines = chunk_lines

    def run(
        self,
        ratings_csv_path: str,
        output_tsv_path: str,
        allowed_movies: Optional[Set[int]] = None,
        max_rows: Optional[int] = None,
        work_dir: Optional[str] = None,
    ) -> MapReduceMetrics:
        """Execute Stage 1, Stage 2, and Stage 3 MapReduce jobs end-to-end."""
        t0 = time.perf_counter()
        metrics = MapReduceMetrics(output_path=os.path.abspath(output_tsv_path))

        out_dir = os.path.dirname(os.path.abspath(output_tsv_path))
        os.makedirs(out_dir, exist_ok=True)

        cleanup_work_dir = False
        if work_dir is None:
            work_dir = tempfile.mkdtemp(prefix="cinematch_mr_")
            cleanup_work_dir = True
        else:
            os.makedirs(work_dir, exist_ok=True)

        try:
            # --- JOB 1: Raw Ratings -> User Grouping -> Mean-Centered Pairs ---
            s1_map = os.path.join(work_dir, "s1_map.tsv")
            s1_shuffle = os.path.join(work_dir, "s1_shuffle.tsv")
            s1_reduce = os.path.join(work_dir, "s1_reduce.tsv")

            with (
                open(ratings_csv_path, "r", encoding="utf-8") as in_fh,
                open(s1_map, "w", encoding="utf-8", newline="\n") as out_fh,
            ):
                metrics.stage1_mapped = map_ratings(
                    in_fh, out_fh, allowed_movies=allowed_movies, max_rows=max_rows
                )
            print(f"[Job 1] Mapped {metrics.stage1_mapped:,} ratings...", flush=True)

            shuffle_dir_1 = os.path.join(work_dir, "shuffle_1")
            os.makedirs(shuffle_dir_1, exist_ok=True)
            external_shuffle_sort(
                s1_map, s1_shuffle, shuffle_dir_1, chunk_lines=self.chunk_lines
            )
            if os.path.exists(s1_map):
                os.remove(s1_map)

            with (
                open(s1_shuffle, "r", encoding="utf-8") as in_fh,
                open(s1_reduce, "w", encoding="utf-8", newline="\n") as out_fh,
            ):
                metrics.stage1_reduced_pairs = reduce_user_pairs(
                    in_fh, out_fh, max_items_per_user=self.max_items_per_user
                )
            if os.path.exists(s1_shuffle):
                os.remove(s1_shuffle)
            print(
                f"[Job 1] Emitted {metrics.stage1_reduced_pairs:,} pairwise contributions.",
                flush=True,
            )

            # --- JOB 2: Pair Contributions -> Combiner/Shuffle -> Cosine Similarity ---
            s2_map = os.path.join(work_dir, "s2_map.tsv")
            s2_shuffle = os.path.join(work_dir, "s2_shuffle.tsv")
            s2_reduce = os.path.join(work_dir, "s2_reduce.tsv")

            with (
                open(s1_reduce, "r", encoding="utf-8") as in_fh,
                open(s2_map, "w", encoding="utf-8", newline="\n") as out_fh,
            ):
                metrics.stage2_mapped = map_pairs(in_fh, out_fh)

            if os.path.exists(s1_reduce):
                os.remove(s1_reduce)

            shuffle_dir_2 = os.path.join(work_dir, "shuffle_2")
            os.makedirs(shuffle_dir_2, exist_ok=True)
            external_shuffle_sort(
                s2_map,
                s2_shuffle,
                shuffle_dir_2,
                chunk_lines=self.chunk_lines,
                combiner_fn=combine_pairs,
            )
            if os.path.exists(s2_map):
                os.remove(s2_map)

            with (
                open(s2_shuffle, "r", encoding="utf-8") as in_fh,
                open(s2_reduce, "w", encoding="utf-8", newline="\n") as out_fh,
            ):
                metrics.stage2_similarity_edges = reduce_similarity(
                    in_fh,
                    out_fh,
                    min_co_ratings=self.min_co_ratings,
                    shrinkage=self.shrinkage,
                    min_similarity=self.min_similarity,
                )
            if os.path.exists(s2_shuffle):
                os.remove(s2_shuffle)
            print(
                f"[Job 2] Computed {metrics.stage2_similarity_edges:,} cosine similarity edges.",
                flush=True,
            )

            # --- JOB 3: Similarity Edges -> Shuffle by Movie -> Top-K Pruning ---
            s3_map = os.path.join(work_dir, "s3_map.tsv")
            s3_shuffle = os.path.join(work_dir, "s3_shuffle.tsv")

            with (
                open(s2_reduce, "r", encoding="utf-8") as in_fh,
                open(s3_map, "w", encoding="utf-8", newline="\n") as out_fh,
            ):
                metrics.stage3_mapped = map_topk(in_fh, out_fh)

            if os.path.exists(s2_reduce):
                os.remove(s2_reduce)

            shuffle_dir_3 = os.path.join(work_dir, "shuffle_3")
            os.makedirs(shuffle_dir_3, exist_ok=True)
            external_shuffle_sort(
                s3_map, s3_shuffle, shuffle_dir_3, chunk_lines=self.chunk_lines
            )
            if os.path.exists(s3_map):
                os.remove(s3_map)

            with (
                open(s3_shuffle, "r", encoding="utf-8") as in_fh,
                open(output_tsv_path, "w", encoding="utf-8", newline="\n") as out_fh,
            ):
                metrics.stage3_topk_edges = reduce_topk(
                    in_fh, out_fh, top_k=self.top_k
                )
            if os.path.exists(s3_shuffle):
                os.remove(s3_shuffle)

        finally:
            if cleanup_work_dir and os.path.exists(work_dir):
                shutil.rmtree(work_dir, ignore_errors=True)

        metrics.elapsed_seconds = round(time.perf_counter() - t0, 3)
        return metrics


def run_in_memory_pipeline(
    rating_lines: Iterable[str],
    min_co_ratings: int = 2,
    shrinkage: float = 0.0,
    min_similarity: float = 0.0,
    top_k: int = 50,
    max_items_per_user: int = 0,
) -> Dict[int, List[tuple[int, float, int]]]:
    """Deterministic in-memory MapReduce pipeline helper for unit tests and small fixtures."""
    s1_map_buf = io.StringIO()
    map_ratings(rating_lines, s1_map_buf)

    s1_sorted = sorted(s1_map_buf.getvalue().splitlines(keepends=True), key=_extract_sort_key)
    s1_red_buf = io.StringIO()
    reduce_user_pairs(s1_sorted, s1_red_buf, max_items_per_user=max_items_per_user)

    s2_map_buf = io.StringIO()
    map_pairs(s1_red_buf.getvalue().splitlines(keepends=True), s2_map_buf)

    s2_sorted = sorted(s2_map_buf.getvalue().splitlines(keepends=True), key=_extract_sort_key)
    s2_comb_buf = io.StringIO()
    combine_pairs(s2_sorted, s2_comb_buf)

    s2_red_buf = io.StringIO()
    reduce_similarity(
        s2_comb_buf.getvalue().splitlines(keepends=True),
        s2_red_buf,
        min_co_ratings=min_co_ratings,
        shrinkage=shrinkage,
        min_similarity=min_similarity,
    )

    s3_map_buf = io.StringIO()
    map_topk(s2_red_buf.getvalue().splitlines(keepends=True), s3_map_buf)

    s3_sorted = sorted(s3_map_buf.getvalue().splitlines(keepends=True), key=_extract_sort_key)
    s3_red_buf = io.StringIO()
    reduce_topk(s3_sorted, s3_red_buf, top_k=top_k)

    graph: Dict[int, List[tuple[int, float, int]]] = {}
    for line in s3_red_buf.getvalue().splitlines():
        if not line.strip():
            continue
        movie_str, rest = line.split("\t", 1)
        nbr_str, sim_str, cnt_str = rest.split(",")
        graph.setdefault(int(movie_str), []).append(
            (int(nbr_str), float(sim_str), int(cnt_str))
        )
    return graph
