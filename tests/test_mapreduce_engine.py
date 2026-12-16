"""Tests for the CineMatch MapReduce Item-Based Collaborative Filtering Engine."""

from __future__ import annotations

import io
import math
from pathlib import Path

import pytest

from recommender.combiner_pairs import combine_pairs
from recommender.hadoop_runner import HadoopConfig, HadoopJavaRunner, HadoopStreamingRunner
from recommender.local_runner import LocalMapReduceRunner, run_in_memory_pipeline
from recommender.mapper_pairs import map_pairs
from recommender.mapper_ratings import map_ratings
from recommender.predictor import ItemCFPredictor, MovieMeta, NeighborEdge, load_similarity_tsv
from recommender.reducer_similarity import compute_cosine_similarity, reduce_similarity
from recommender.reducer_topk import reduce_topk
from recommender.reducer_user_pairs import reduce_user_pairs


SAMPLE_RATINGS_CSV = [
    "userId,movieId,rating,timestamp\n",
    # User 1 likes Sci-Fi (movies 10, 20), dislikes Romance (30)
    "1,10,5.0,1000\n",
    "1,20,4.5,1001\n",
    "1,30,1.5,1002\n",
    # User 2 likes Sci-Fi (10, 20, 40), dislikes Romance (30)
    "2,10,4.5,1003\n",
    "2,20,5.0,1004\n",
    "2,30,2.0,1005\n",
    "2,40,4.5,1006\n",
    # User 3 dislikes Sci-Fi (10, 20), likes Romance (30, 50)
    "3,10,1.5,1007\n",
    "3,20,2.0,1008\n",
    "3,30,5.0,1009\n",
    "3,50,4.5,1010\n",
    # User 4 likes Sci-Fi (10, 20, 40)
    "4,10,5.0,1011\n",
    "4,20,4.0,1012\n",
    "4,40,5.0,1013\n",
    # Single-rating user (cannot form pairs)
    "5,10,4.0,1014\n",
    # Zero-variance user (all identical ratings)
    "6,10,4.0,1015\n",
    "6,20,4.0,1016\n",
    # Malformed rows should be ignored cleanly
    "bad,row,x,0\n",
    "7,99,9.5,1017\n",
]


def test_mapper_ratings_parses_and_filters():
    out = io.StringIO()
    count = map_ratings(SAMPLE_RATINGS_CSV, out)
    lines = out.getvalue().splitlines()
    # 17 valid rating rows (19 total - 1 header - 2 malformed/out-of-range)
    assert count == 17
    assert lines[0] == "1\t10,5"
    assert lines[1] == "1\t20,4.5"


def test_mapper_ratings_respects_allowed_movies():
    out = io.StringIO()
    count = map_ratings(SAMPLE_RATINGS_CSV, out, allowed_movies={10, 20})
    assert count == 11
    for line in out.getvalue().splitlines():
        _, val = line.split("\t")
        mid = int(val.split(",")[0])
        assert mid in {10, 20}


def test_reducer_user_pairs_centers_and_canonicalizes():
    # User 1 ratings: 10->5.0, 20->4.0, 30->0.0? Use clean numbers: 5.0, 4.0, 3.0 -> mean=4.0
    mapped = [
        "1\t30,3.0\n",
        "1\t10,5.0\n",
        "1\t20,4.0\n",
        "2\t10,4.0\n",  # single rating -> ignored
        "3\t10,3.0\n",  # zero variance -> ignored
        "3\t20,3.0\n",
    ]
    out = io.StringIO()
    emitted = reduce_user_pairs(mapped, out, max_items_per_user=0)
    assert emitted == 3
    lines = out.getvalue().splitlines()
    # User 1 centered: 10->+1.0, 20->0.0, 30->-1.0
    assert lines[0].startswith("10|20\t0.000000,1.000000,0.000000,1")
    assert lines[1].startswith("10|30\t-1.000000,1.000000,1.000000,1")
    assert lines[2].startswith("20|30\t-0.000000,0.000000,1.000000,1") or lines[2].startswith(
        "20|30\t0.000000,0.000000,1.000000,1"
    )


def test_combiner_and_cosine_similarity_math():
    raw_pairs = [
        "10|20\t1.0,1.0,4.0,1\n",
        "10|20\t2.0,4.0,1.0,1\n",
        "10|30\t-2.0,4.0,1.0,1\n",
    ]
    mapped = io.StringIO()
    map_pairs(raw_pairs, mapped)

    combined = io.StringIO()
    combine_pairs(sorted(mapped.getvalue().splitlines(keepends=True)), combined)
    comb_lines = combined.getvalue().splitlines()
    assert len(comb_lines) == 2
    assert comb_lines[0] == "10|20\t3.000000,5.000000,5.000000,2"

    # Expected cosine similarity for 10|20: 3 / (sqrt(5) * sqrt(5)) = 0.6
    sim_no_shrink = compute_cosine_similarity(3.0, 5.0, 5.0, 2, shrinkage=0.0)
    assert math.isclose(sim_no_shrink, 0.6, rel_tol=1e-6)

    # With shrinkage=10 and count=2: 0.6 * (2 / 10) = 0.12
    sim_shrink = compute_cosine_similarity(3.0, 5.0, 5.0, 2, shrinkage=10.0)
    assert math.isclose(sim_shrink, 0.12, rel_tol=1e-6)

    reduced = io.StringIO()
    reduce_similarity(
        comb_lines,
        reduced,
        min_co_ratings=2,
        shrinkage=0.0,
        min_similarity=0.1,
    )
    red_lines = reduced.getvalue().splitlines()
    # 10|30 is negative (-1.0) so filtered out by min_similarity=0.1; 10|20 emits both directions
    assert red_lines == [
        "10\t20,0.600000,2",
        "20\t10,0.600000,2",
    ]


def test_reducer_topk_limits_and_orders_deterministically():
    edges = [
        "10\t20,0.500000,5\n",
        "10\t30,0.900000,4\n",
        "10\t40,0.750000,10\n",
        "10\t50,0.750000,3\n",
    ]
    out = io.StringIO()
    kept = reduce_topk(edges, out, top_k=2)
    assert kept == 2
    assert out.getvalue().splitlines() == [
        "10\t30,0.900000,4",
        "10\t40,0.750000,10",
    ]


def test_local_disk_mapreduce_runner_reproducible(tmp_path: Path):
    ratings_file = tmp_path / "ratings.csv"
    ratings_file.write_text("".join(SAMPLE_RATINGS_CSV), encoding="utf-8")

    out1 = tmp_path / "sim1.tsv"
    out2 = tmp_path / "sim2.tsv"

    runner = LocalMapReduceRunner(
        min_co_ratings=2,
        shrinkage=0.0,
        min_similarity=0.1,
        top_k=10,
        chunk_lines=5,  # Force multi-chunk external merge sort!
    )
    m1 = runner.run(str(ratings_file), str(out1))
    m2 = runner.run(str(ratings_file), str(out2))

    assert out1.read_text(encoding="utf-8") == out2.read_text(encoding="utf-8")
    assert m1.stage1_mapped == 17
    assert m1.stage3_topk_edges > 0
    assert m2.stage3_topk_edges == m1.stage3_topk_edges

    graph = load_similarity_tsv(str(out1))
    # Movies 10 and 20 (both Sci-Fi liked/disliked together) must be strong positive neighbors
    neighbors_10 = {e.neighbor_id: e.similarity for e in graph.get(10, [])}
    assert 20 in neighbors_10
    assert neighbors_10[20] > 0.7
    # Movie 30 (opposite ratings from 10) must NOT be a positive neighbor of 10
    assert 30 not in neighbors_10


def test_predictor_ranks_excludes_rated_and_explains():
    graph_raw = run_in_memory_pipeline(
        SAMPLE_RATINGS_CSV,
        min_co_ratings=2,
        shrinkage=0.0,
        min_similarity=0.05,
        top_k=20,
    )
    graph = {
        mid: [NeighborEdge(n, s, c) for n, s, c in edges]
        for mid, edges in graph_raw.items()
    }
    meta = {
        10: MovieMeta(10, "Inception", ["Sci-Fi", "Thriller"], avg_rating=4.5, rating_count=500),
        20: MovieMeta(20, "Interstellar", ["Sci-Fi", "Drama"], avg_rating=4.6, rating_count=450),
        30: MovieMeta(30, "The Notebook", ["Romance", "Drama"], avg_rating=3.9, rating_count=300),
        40: MovieMeta(40, "Blade Runner 2049", ["Sci-Fi"], avg_rating=4.3, rating_count=350),
        50: MovieMeta(50, "Pride & Prejudice", ["Romance"], avg_rating=4.1, rating_count=200),
    }

    predictor = ItemCFPredictor(similarity_graph=graph)

    # User rated 10 (5.0) and 30 (1.5) -> should recommend 20 & 40, exclude 10 & 30
    recs = predictor.recommend_for_user(
        user_ratings={10: 5.0, 30: 1.5},
        movie_meta=meta,
        fallback_candidates=list(meta.values()),
        limit=5,
    )
    rec_ids = [r.movie_id for r in recs]
    assert 10 not in rec_ids
    assert 30 not in rec_ids
    assert 20 in rec_ids
    top_rec = recs[0]
    assert top_rec.movie_id in {20, 40}
    assert not top_rec.is_fallback
    assert top_rec.driver_movie_id == 10
    assert "Inception" in top_rec.reason

    # Cold-start user (0 ratings) receives popular fallback without crashing
    cold_recs = predictor.recommend_for_user(
        user_ratings={},
        movie_meta=meta,
        fallback_candidates=list(meta.values()),
        limit=3,
    )
    assert len(cold_recs) == 3
    assert all(r.is_fallback for r in cold_recs)


def test_hadoop_streaming_runner_builds_three_jobs():
    runner = HadoopStreamingRunner(
        HadoopConfig(streaming_jar="/opt/hadoop/hadoop-streaming.jar")
    )
    cmds = runner.execute(dry_run=True)
    assert len(cmds) == 3
    assert "mapper_ratings.py" in cmds[0]
    assert "combiner_pairs.py" in cmds[1]
    assert "reducer_topk.py" in cmds[2]


def test_hadoop_java_runner_builds_driver_command():
    runner = HadoopJavaRunner(
        HadoopConfig(
            input_path="/cinematch/input/ratings.csv",
            output_base="/cinematch/output",
            min_co_ratings=5,
            top_k=50,
            local_mode=False,
        )
    )
    cmd = runner.execute(dry_run=True)
    assert "cinematch-mapreduce.jar" in cmd
    assert "cinematch.min.co.ratings=5" in cmd
    assert "cinematch.top.k=50" in cmd
