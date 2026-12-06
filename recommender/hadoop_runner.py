"""Hadoop Streaming Runner for the CineMatch Item-Based CF MapReduce Pipeline.

Uses the exact same Mapper, Combiner, and Reducer Python scripts as the local
MapReduce runner so the pipeline scales seamlessly from local execution to HDFS/YARN.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class HadoopConfig:
    hadoop_bin: str = "hadoop"
    streaming_jar: str = os.getenv("HADOOP_STREAMING_JAR", "")
    input_path: str = os.getenv("HADOOP_INPUT_PATH", "/cinematch/input/ratings.csv")
    output_base: str = os.getenv("HADOOP_OUTPUT_PATH", "/cinematch/output")
    min_co_ratings: int = int(os.getenv("RECOMMENDER_MIN_CO_RATINGS", "5"))
    shrinkage: float = float(os.getenv("RECOMMENDER_SHRINKAGE", "25"))
    min_similarity: float = float(os.getenv("RECOMMENDER_MIN_SIMILARITY", "0.05"))
    top_k: int = int(os.getenv("RECOMMENDER_TOP_K", "50"))
    max_items_per_user: int = 250
    num_reducers: int = 4


class HadoopStreamingRunner:
    """Builds and optionally executes Hadoop Streaming commands for all 3 MapReduce jobs."""

    def __init__(self, config: Optional[HadoopConfig] = None) -> None:
        self.config = config or HadoopConfig()
        self.pkg_dir = os.path.dirname(os.path.abspath(__file__))

    def _script(self, filename: str) -> str:
        return os.path.join(self.pkg_dir, filename)

    def build_commands(self) -> List[List[str]]:
        """Return the 3 Hadoop Streaming CLI commands for Job 1, Job 2, and Job 3."""
        jar = self.config.streaming_jar or "$HADOOP_STREAMING_JAR"
        stage1_out = f"{self.config.output_base}/stage1_pairs"
        stage2_out = f"{self.config.output_base}/stage2_similarity"
        stage3_out = f"{self.config.output_base}/stage3_topk"

        job1 = [
            self.config.hadoop_bin,
            "jar",
            jar,
            "-D",
            f"mapreduce.job.reduces={self.config.num_reducers}",
            "-files",
            f"{self._script('mapper_ratings.py')},{self._script('reducer_user_pairs.py')}",
            "-mapper",
            "python3 mapper_ratings.py",
            "-reducer",
            f"python3 reducer_user_pairs.py --max-items-per-user {self.config.max_items_per_user}",
            "-input",
            self.config.input_path,
            "-output",
            stage1_out,
        ]

        job2 = [
            self.config.hadoop_bin,
            "jar",
            jar,
            "-D",
            f"mapreduce.job.reduces={self.config.num_reducers}",
            "-files",
            (
                f"{self._script('mapper_pairs.py')},"
                f"{self._script('combiner_pairs.py')},"
                f"{self._script('reducer_similarity.py')}"
            ),
            "-mapper",
            "python3 mapper_pairs.py",
            "-combiner",
            "python3 combiner_pairs.py",
            "-reducer",
            (
                "python3 reducer_similarity.py "
                f"--min-co-ratings {self.config.min_co_ratings} "
                f"--shrinkage {self.config.shrinkage} "
                f"--min-similarity {self.config.min_similarity}"
            ),
            "-input",
            stage1_out,
            "-output",
            stage2_out,
        ]

        job3 = [
            self.config.hadoop_bin,
            "jar",
            jar,
            "-D",
            f"mapreduce.job.reduces={self.config.num_reducers}",
            "-files",
            f"{self._script('mapper_topk.py')},{self._script('reducer_topk.py')}",
            "-mapper",
            "python3 mapper_topk.py",
            "-reducer",
            f"python3 reducer_topk.py --top-k {self.config.top_k}",
            "-input",
            stage2_out,
            "-output",
            stage3_out,
        ]

        return [job1, job2, job3]

    def execute(self, dry_run: bool = True) -> List[str]:
        """Run or return formatted Hadoop Streaming commands."""
        commands = self.build_commands()
        formatted = [" ".join(cmd) for cmd in commands]
        if dry_run:
            return formatted

        if not self.config.streaming_jar or not os.path.exists(self.config.streaming_jar):
            raise FileNotFoundError(
                "HADOOP_STREAMING_JAR is not configured or does not exist on disk."
            )

        for cmd in commands:
            subprocess.run(cmd, check=True)
        return formatted
