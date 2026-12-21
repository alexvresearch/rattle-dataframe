"""Time top-100, Parquet projection and their composition on one Linux CPU."""
import argparse
import hashlib
import heapq
import json
import os
import platform
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

cpus = os.sched_getaffinity(0)
os.sched_setaffinity(0, {min(cpus)})
for var in ("POLARS_MAX_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
            "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "ARROW_IO_THREADS"):
    os.environ[var] = "1"

import pyarrow as pa

pa.set_cpu_count(1)
pa.set_io_thread_count(1)

import numpy as np
import pandas as pd
import polars as pl
import pyarrow.parquet as pq

SEED = 12345
K = 100
WARMUPS = 2
COLUMNS = ["id", "score"]
RANK = ["score", "id"]


def fixture(size):
    """One input order. Break score ties by id, which equals input position."""
    rng = np.random.default_rng(SEED)
    scores = rng.integers(-65536, 65536, size=size, dtype=np.int64)
    if size > K:
        # Force a tie across the cutoff even for small smoke-test inputs.
        rank = np.argpartition(scores, size - K)
        scores[rank[-K - 1]] = scores[rank[-K]]
    ids = np.arange(size, dtype=np.int64)
    pairs = np.column_stack((ids, scores)).astype("<i8", copy=False)
    columns = {"id": ids, "score": scores}
    for i in range(6):
        columns[f"payload{i}"] = rng.integers(-(2**62), 2**62, size=size, dtype=np.int64)
    sink = pa.BufferOutputStream()
    pq.write_table(pa.table(columns), sink, row_group_size=size, compression="NONE",
                   use_dictionary=False, data_page_version="1.0")
    return pairs, sink.getvalue().to_pybytes()


def reference(pairs):
    """Independent ranking, including the first row excluded by the cutoff."""
    ranked = heapq.nsmallest(K + 1, enumerate(map(int, pairs[:, 1])),
                             key=lambda row: (-row[1], row[0]))
    if len(ranked) > K and ranked[K][1] != ranked[K - 1][1]:
        raise ValueError("fixture lacks a tie at rank 100")
    return np.array(ranked[:K], dtype="<i8")


def pandas_top(frame):
    return frame.nlargest(K, "score", keep="first")


def polars_top(frame):
    return (frame.top_k(K, by=RANK, reverse=[False, True])
            .sort(RANK, descending=[True, False]))


def pandas_project(raw):
    return pd.read_parquet(pa.BufferReader(raw), engine="pyarrow",
                           columns=COLUMNS, use_threads=False)


def polars_project(raw):
    return pl.read_parquet(raw, columns=COLUMNS, parallel="none")


def timed(fn, *args):
    start = time.perf_counter_ns()
    result = fn(*args)
    ns = time.perf_counter_ns() - start
    if list(result.columns) != COLUMNS:
        raise ValueError(f"unexpected output columns: {result.columns}")
    return ns, result.to_numpy()


def rattle(proc, command, expected):
    # Rattle reports only the time inside the query, before sending its output.
    signal.alarm(120)
    try:
        proc.stdin.write(command.encode("ascii") + b"\n")
        proc.stdin.flush()
        header = proc.stdout.readline(128)
        if not header.endswith(b"\n"):
            raise RuntimeError(f"{command}: invalid or missing header {header!r}")
        ns, length = map(int, header.split())
        if length != expected.nbytes:
            raise ValueError(f"{command}: expected {expected.nbytes} bytes, got {length}")
        data = proc.stdout.read(length)
        if len(data) != length:
            raise RuntimeError(f"{command}: truncated result ({len(data)}/{length})")
        return ns, np.frombuffer(data, dtype="<i8").reshape(expected.shape)
    finally:
        signal.alarm(0)


def measure(proc, task, expected, pandas_job, polars_job, rounds):
    jobs = {
        "rattle_old": lambda: rattle(proc, task + "_old", expected),
        "rattle_new": lambda: rattle(proc, task + "_new", expected),
        "pandas": pandas_job,
        "polars": polars_job,
    }
    names = list(jobs)
    samples = {name: [] for name in names}
    for i in range(-WARMUPS, rounds):
        offset = i % len(names)
        for name in names[offset:] + names[:offset]:
            ns, actual = jobs[name]()
            if ns <= 0:
                raise ValueError(f"{task} {name} took {ns} ns, increase --rows")
            np.testing.assert_array_equal(actual, expected, strict=True,
                                          err_msg=f"{task} {name} round {i}")
            if i >= 0:
                samples[name].append(ns)
    summaries = {}
    for name, times in samples.items():
        mid, low, high = statistics.median(times), min(times), max(times)
        summaries[name] = dict(median=mid, minimum=low, maximum=high)
        print(f"{task:<10} {name:<11} {mid/1e6:.3f} ms "
              f"[{low/1e6:.3f}, {high/1e6:.3f}]", file=sys.stderr)
    return dict(output_rows=len(expected), samples_ns=samples, summary_ns=summaries,
                output_sha256=hashlib.sha256(expected.tobytes()).hexdigest())


def benchmark(binary, size, rounds):
    pairs, raw = fixture(size)
    top = reference(pairs)
    pdf = pd.DataFrame(pairs, columns=COLUMNS, copy=True)
    pldf = pl.DataFrame(pairs, schema=COLUMNS, orient="row")
    results = {}
    with tempfile.TemporaryDirectory() as directory:
        pairs.tofile(Path(directory, "rows.bin"))
        Path(directory, "wide.parquet").write_bytes(raw)
        with subprocess.Popen([binary], cwd=directory, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as proc:
            try:
                results["top"] = measure(
                    proc, "top", top, lambda: timed(pandas_top, pdf),
                    lambda: timed(polars_top, pldf), rounds)
                results["project"] = measure(
                    proc, "project", pairs, lambda: timed(pandas_project, raw),
                    lambda: timed(polars_project, raw), rounds)
                results["file_top"] = measure(
                    proc, "file_top", top,
                    lambda: timed(lambda: pandas_top(pandas_project(raw))),
                    lambda: timed(lambda: polars_top(polars_project(raw))), rounds)
                proc.stdin.close()
                if proc.wait(timeout=10):
                    raise RuntimeError(f"Rattle exited with status {proc.returncode}")
            finally:
                if proc.poll() is None:
                    proc.kill()
    return dict(rows=size, parquet_bytes=len(raw), parquet_sha256=hashlib.sha256(raw).hexdigest(),
                rows_sha256=hashlib.sha256(pairs.tobytes()).hexdigest(), queries=results)


def timeout(signum, frame):
    raise TimeoutError("Rattle response exceeded 120 seconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=Path("/query"))
    parser.add_argument("--rows", type=int, default=250_000)
    parser.add_argument("--rounds", type=int, default=12)
    args = parser.parse_args()
    if args.rows < 1 or args.rounds < 1:
        parser.error("--rows and --rounds must be positive")
    if (pl.thread_pool_size(), pa.cpu_count(), pa.io_thread_count()) != (1, 1, 1):
        raise RuntimeError("expected one worker per pool")
    signal.signal(signal.SIGALRM, timeout)
    binary = args.binary.resolve(strict=True)
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo")
                .read_text().splitlines() if line.startswith("model name")), "unknown")
    report = dict(
        revision=os.getenv("RATTLE_REVISION") or os.getenv("GITHUB_SHA"),
        run_id=os.getenv("GITHUB_RUN_ID"), host_arch=os.getenv("RATTLE_HOST_ARCH"),
        cpu=cpu, system=platform.system(), arch=platform.machine(), kernel=platform.release(),
        available_cpus=len(cpus), pinned_cpu=min(cpus), load_before=os.getloadavg(),
        python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
        polars=pl.__version__, polars_threads=pl.thread_pool_size(),
        pyarrow=pa.__version__, arrow_threads=pa.cpu_count(), arrow_io_threads=pa.io_thread_count(),
        binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
        driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        seed=SEED, k=K, rounds=args.rounds, warmups=WARMUPS,
        columns=8, projected=COLUMNS, parquet="one row group, data page v1, PLAIN, uncompressed",
    )
    report["datasets"] = [benchmark(binary, args.rows, args.rounds)]
    report["load_after"] = os.getloadavg()
    report["validated_queries"] = sum(
        len(times) + WARMUPS for dataset in report["datasets"]
        for query in dataset["queries"].values() for times in query["samples_ns"].values()
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
