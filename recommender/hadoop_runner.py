"""Hadoop Streaming Runner for the CineMatch Item-Based CF MapReduce Pipeline.

Uses the exact same Mapper, Combiner, and Reducer Python scripts as the local
MapReduce runner so the pipeline scales seamlessly from local Hadoop Streaming
(`fs.defaultFS=file:///`, `mapreduce.framework.name=local`) to HDFS/YARN.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import List, Optional


def _default_streaming_jar() -> str:
    env_jar = os.getenv("HADOOP_STREAMING_JAR", "").strip()
    if env_jar:
        return env_jar
    hadoop_home = os.getenv("HADOOP_HOME", r"C:\hadoop\hadoop-3.4.3")
    candidate = os.path.join(
        hadoop_home, "share", "hadoop", "tools", "lib", "hadoop-streaming-3.4.3.jar"
    )
    return candidate if os.path.exists(candidate) else ""


@dataclass
class HadoopConfig:
    hadoop_bin: str = "hadoop.cmd" if os.name == "nt" else "hadoop"
    streaming_jar: str = ""
    input_path: str = os.getenv("HADOOP_INPUT_PATH", "/cinematch/input/ratings.csv")
    output_base: str = os.getenv("HADOOP_OUTPUT_PATH", "/cinematch/output")
    min_co_ratings: int = int(os.getenv("RECOMMENDER_MIN_CO_RATINGS", "5"))
    shrinkage: float = float(os.getenv("RECOMMENDER_SHRINKAGE", "25"))
    min_similarity: float = float(os.getenv("RECOMMENDER_MIN_SIMILARITY", "0.05"))
    top_k: int = int(os.getenv("RECOMMENDER_TOP_K", "50"))
    max_items_per_user: int = 50
    num_reducers: int = 4
    local_mode: bool = False
    python_bin: str = ""
    allowed_movies_file: Optional[str] = None
    max_rows: Optional[int] = None

    def __post_init__(self) -> None:
        if not self.streaming_jar:
            self.streaming_jar = _default_streaming_jar()
        if not self.python_bin:
            if os.name == "nt":
                self.python_bin = sys.executable.replace("\\", "/")
            else:
                self.python_bin = "python3"


class HadoopStreamingRunner:
    """Builds and executes Hadoop Streaming commands for all 3 MapReduce jobs."""

    def __init__(self, config: Optional[HadoopConfig] = None) -> None:
        self.config = config or HadoopConfig()
        self.pkg_dir = os.path.dirname(os.path.abspath(__file__))

    def _script(self, filename: str) -> str:
        return os.path.join(self.pkg_dir, filename)

    def _hadoop_exe(self) -> str:
        if os.name == "nt" and self.config.hadoop_bin == "hadoop.cmd":
            found = shutil.which("hadoop.cmd") or shutil.which("hadoop")
            return found or "hadoop.cmd"
        return self.config.hadoop_bin

    @staticmethod
    def _to_hadoop_uri(path: str, local_mode: bool) -> str:
        if not local_mode:
            return path
        if path.startswith("file:/"):
            return path
        norm = os.path.abspath(path).replace("\\", "/")
        return f"file:///{norm}" if not norm.startswith("/") else f"file://{norm}"

    def _files_args(self, paths: List[str]) -> List[str]:
        if os.name == "nt":
            # Windows hadoop.cmd splits comma-separated args in `for %i in (%*)`;
            # repeating `-file` avoids commas while shipping files to Streaming tasks.
            args: List[str] = []
            for p in paths:
                args.extend(["-file", os.path.abspath(p)])
            return args
        return ["-files", ",".join(paths)]

    def build_commands(self) -> List[List[str]]:
        """Return the 3 Hadoop Streaming CLI commands for Job 1, Job 2, and Job 3."""
        jar = self.config.streaming_jar or "$HADOOP_STREAMING_JAR"
        hadoop_exe = self._hadoop_exe()
        py = self.config.python_bin

        common_conf: List[str] = []
        if self.config.local_mode:
            common_conf = [
                "-D",
                "fs.defaultFS=file:///",
                "-D",
                "mapreduce.framework.name=local",
            ]
        else:
            common_conf = [
                "-D",
                f"mapreduce.job.reduces={self.config.num_reducers}",
            ]

        input_uri = self._to_hadoop_uri(self.config.input_path, self.config.local_mode)
        out_base = self.config.output_base.rstrip("/\\")
        stage1_out = self._to_hadoop_uri(
            os.path.join(out_base, "stage1_pairs") if self.config.local_mode else f"{out_base}/stage1_pairs",
            self.config.local_mode,
        )
        stage2_out = self._to_hadoop_uri(
            os.path.join(out_base, "stage2_similarity") if self.config.local_mode else f"{out_base}/stage2_similarity",
            self.config.local_mode,
        )
        stage3_out = self._to_hadoop_uri(
            os.path.join(out_base, "stage3_topk") if self.config.local_mode else f"{out_base}/stage3_topk",
            self.config.local_mode,
        )

        j1_files = [
            self._script("mapper_ratings.py"),
            self._script("reducer_user_pairs.py"),
        ]
        j1_mapper = f'"{py}" mapper_ratings.py'
        if self.config.allowed_movies_file:
            j1_files.append(self.config.allowed_movies_file)
            j1_mapper += f" --allowed-movies-file {os.path.basename(self.config.allowed_movies_file)}"
        if self.config.max_rows:
            j1_mapper += f" --max-rows {self.config.max_rows}"

        job1 = [
            hadoop_exe,
            "jar",
            jar,
            *common_conf,
            *self._files_args(j1_files),
            "-mapper",
            j1_mapper,
            "-reducer",
            f'"{py}" reducer_user_pairs.py --max-items-per-user {self.config.max_items_per_user}',
            "-input",
            input_uri,
            "-output",
            stage1_out,
        ]

        job2 = [
            hadoop_exe,
            "jar",
            jar,
            *common_conf,
            *self._files_args(
                [
                    self._script("mapper_pairs.py"),
                    self._script("combiner_pairs.py"),
                    self._script("reducer_similarity.py"),
                ]
            ),
            "-mapper",
            f'"{py}" mapper_pairs.py',
            "-combiner",
            f'"{py}" combiner_pairs.py',
            "-reducer",
            (
                f'"{py}" reducer_similarity.py '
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
            hadoop_exe,
            "jar",
            jar,
            *common_conf,
            *self._files_args(
                [
                    self._script("mapper_topk.py"),
                    self._script("reducer_topk.py"),
                ]
            ),
            "-mapper",
            f'"{py}" mapper_topk.py',
            "-reducer",
            f'"{py}" reducer_topk.py --top-k {self.config.top_k}',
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

        run_cwd = None
        if self.config.local_mode:
            out_base = os.path.abspath(self.config.output_base)
            for sub in ("stage1_pairs", "stage2_similarity", "stage3_topk"):
                target = os.path.join(out_base, sub)
                if os.path.exists(target):
                    shutil.rmtree(target, ignore_errors=True)
            run_cwd = os.path.join(out_base, "_hadoop_work")
            os.makedirs(run_cwd, exist_ok=True)

        for idx, cmd in enumerate(commands, start=1):
            print(f"[Hadoop Streaming Job {idx}/3] Starting...", flush=True)
            subprocess.run(cmd, check=True, cwd=run_cwd)
        return formatted


class HadoopJavaRunner:
    """Builds and executes the native Java Hadoop MapReduce JAR (CineMatchDriver)."""

    def __init__(self, config: Optional[HadoopConfig] = None, jar_path: Optional[str] = None) -> None:
        self.config = config or HadoopConfig()
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.jar_path = jar_path or os.path.join(
            root_dir, "recommender", "artifacts", "cinematch-mapreduce.jar"
        )
        self.build_script = os.path.join(root_dir, "mapreduce_java", "build.ps1")

    def _hadoop_exe(self) -> str:
        if os.name == "nt" and self.config.hadoop_bin == "hadoop.cmd":
            found = shutil.which("hadoop.cmd") or shutil.which("hadoop")
            return found or "hadoop.cmd"
        return self.config.hadoop_bin

    @staticmethod
    def _to_hadoop_uri(path: str, local_mode: bool) -> str:
        if not local_mode:
            return path
        if path.startswith("file:/"):
            return path
        norm = os.path.abspath(path).replace("\\", "/")
        return f"file:///{norm}" if not norm.startswith("/") else f"file://{norm}"

    def build_jar(self) -> str:
        """Compile Java MapReduce sources into cinematch-mapreduce.jar on Windows."""
        if os.name != "nt":
            raise RuntimeError("Automated build.ps1 is configured for Windows; run javac/jar on Linux.")
        subprocess.run(
            ["powershell", "-ExecutionPolicy", "Bypass", "-File", self.build_script],
            check=True,
        )
        return self.jar_path

    def build_command(self) -> List[str]:
        """Build the `hadoop jar cinematch-mapreduce.jar` CLI command."""
        hadoop_exe = self._hadoop_exe()
        input_uri = self._to_hadoop_uri(self.config.input_path, self.config.local_mode)
        output_uri = self._to_hadoop_uri(self.config.output_base, self.config.local_mode)

        cmd = [
            hadoop_exe,
            "jar",
            self.jar_path,
        ]
        if self.config.local_mode:
            cmd.extend(["-D", "fs.defaultFS=file:///", "-D", "mapreduce.framework.name=local"])
        else:
            cmd.extend(["-D", f"mapreduce.job.reduces={self.config.num_reducers}"])

        cmd.extend(
            [
                "-D",
                f"cinematch.min.co.ratings={self.config.min_co_ratings}",
                "-D",
                f"cinematch.shrinkage={self.config.shrinkage}",
                "-D",
                f"cinematch.min.similarity={self.config.min_similarity}",
                "-D",
                f"cinematch.top.k={self.config.top_k}",
                "-D",
                f"cinematch.max.items.per.user={self.config.max_items_per_user}",
            ]
        )
        if self.config.allowed_movies_file:
            cmd.extend(["-D", f"cinematch.allowed.movies.file={os.path.abspath(self.config.allowed_movies_file)}"])

        cmd.extend([input_uri, output_uri])
        return cmd

    def execute(self, dry_run: bool = True, auto_build: bool = True) -> str:
        """Compile if needed and execute the 3-stage Java Hadoop MapReduce JAR."""
        cmd = self.build_command()
        formatted = " ".join(cmd)
        if dry_run:
            return formatted

        if auto_build or not os.path.exists(self.jar_path):
            self.build_jar()

        run_cwd = None
        if self.config.local_mode:
            out_base = os.path.abspath(self.config.output_base)
            os.makedirs(out_base, exist_ok=True)
            run_cwd = out_base

        print("[Hadoop Java MapReduce] Running 3-stage CineMatchDriver JAR...", flush=True)
        subprocess.run(cmd, check=True, cwd=run_cwd)
        return formatted
