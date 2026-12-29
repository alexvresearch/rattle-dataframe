"""Check every row from stable sorting and three grouped ranks, then report timings."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import statistics
import subprocess
import sys
import tempfile
import time

cpus = os.sched_getaffinity(0)
os.sched_setaffinity(0, {min(cpus)})
for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[var] = "1"

import numpy as np
import pandas as pd

NULL = -(2**31)
COLUMNS = ["id", "team", "score"]
SEED = 371
WARMUPS = 2
RUN = 1024


def fixtures(size):
    # The wire sentinel is smaller than every present value.
    yield "nullable", np.array([
        [0, NULL, 2], [1, 1, NULL], [2, NULL, NULL], [3, 1, -1],
        [4, NULL, 2], [5, 1, NULL], [6, 1, -1], [7, NULL, NULL],
        [8, 2, 0], [9, 1, 3],
    ], dtype="<i8")
    rng = np.random.default_rng(SEED)
    ids = np.arange(size, dtype="<i8")
    teams = rng.integers(0, 64, size, dtype="<i8")
    scores = rng.integers(-65536, 65536, size, dtype="<i8")
    runs = scores.copy()
    for start in range(0, size, RUN):
        runs[start:start + RUN].sort()
    ties = rng.integers(-4, 4, size, dtype="<i8")
    for name, values in (("runs", runs), ("random", scores), ("ties", ties)):
        yield name, np.column_stack([ids, teams, values])


def oracle(rows):
    # Stable order is explicit. Rank by counting frequencies within each team.
    counts = defaultdict(Counter)
    for _, team, score in rows:
        counts[team][score] += 1
    places = {}
    for team, histogram in counts.items():
        first = 1
        for dense, score in enumerate(sorted(histogram), 1):
            count = histogram[score]
            places[team, score] = (first, dense, first + (count - 1) / 2)
            first += count
    ranks = np.array([places[t, s] for _, t, s in rows])
    order = sorted(range(len(rows)), key=lambda i: (rows[i, 2], i))
    return dict(sort=rows[order], min=ranks[:, 0].astype("<i8"),
                dense=ranks[:, 1].astype("<i8"), average=ranks[:, 2])


def pandas_query(frame, task):
    if task == "sort":
        start = time.perf_counter_ns()
        result = frame.sort_values("score", kind="stable", na_position="first",
                                   ignore_index=True)
        ns = time.perf_counter_ns() - start
        if list(result.columns) != COLUMNS:
            raise ValueError(f"unexpected columns {result.columns}")
        return ns, result.fillna(NULL).to_numpy()
    start = time.perf_counter_ns()
    result = frame.groupby("team", sort=False, dropna=False)["score"].rank(
        method=task, na_option="top")
    ns = time.perf_counter_ns() - start
    if not result.index.equals(frame.index):
        raise ValueError("misaligned ranks")
    return ns, result.to_numpy()


def rattle_query(proc, task, expected):
    signal.alarm(120)
    try:
        proc.stdin.write((task + "\n").encode("ascii"))
        proc.stdin.flush()
        header = proc.stdout.readline(128)
        if not header.endswith(b"\n"):
            raise RuntimeError(f"{task}: invalid header {header!r}")
        ns, length = map(int, header.split())
        if length != expected.nbytes:
            raise ValueError(f"{task}: expected {expected.nbytes} bytes, got {length}")
        data = proc.stdout.read(length)
        if len(data) != length:
            raise RuntimeError(f"{task}: truncated output")
        return ns, np.frombuffer(data, dtype=expected.dtype).reshape(expected.shape)
    finally:
        signal.alarm(0)


def measure(proc, frame, name, task, expected, rounds):
    jobs = {"rattle": lambda: rattle_query(proc, task, expected),
            "pandas": lambda: pandas_query(frame, task)}
    samples = {engine: [] for engine in jobs}
    for i in range(-WARMUPS if rounds else -1, rounds):
        for engine in (reversed(jobs) if i % 2 else jobs):
            ns, actual = jobs[engine]()
            np.testing.assert_array_equal(actual, expected,
                                          err_msg=f"{name} {task} {engine} round {i}")
            if i >= 0:
                if ns <= 0:
                    raise ValueError(f"{task} {engine} took {ns} ns")
                samples[engine].append(ns)
    if not rounds:
        return
    summary = {}
    for engine, times in samples.items():
        mid, low, high = statistics.median(times), min(times), max(times)
        summary[engine] = dict(median=mid, minimum=low, maximum=high)
        print(f"{name:<7} {task:<8} {engine:<7} {mid/1e6:.3f} ms "
              f"[{low/1e6:.3f}, {high/1e6:.3f}]", file=sys.stderr)
    return dict(samples_ns=samples, summary_ns=summary,
                output_sha256=hashlib.sha256(expected.tobytes()).hexdigest())


def benchmark(binary, name, rows, rounds):
    expected = oracle(rows)
    frame = pd.DataFrame(rows, columns=COLUMNS, copy=True)
    if name == "nullable":
        frame = frame.replace(NULL, np.nan)
    with tempfile.TemporaryDirectory() as directory:
        rows.tofile(Path(directory, "rows.bin"))
        with subprocess.Popen([binary], cwd=directory, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as proc:
            try:
                queries = {task: measure(proc, frame, name, task, output, rounds)
                           for task, output in expected.items()}
                proc.stdin.close()
                if proc.wait(timeout=10) or proc.stdout.read():
                    raise RuntimeError("unexpected Rattle exit or trailing output")
            finally:
                if proc.poll() is None:
                    proc.kill()
    return dict(rows=len(rows), input_sha256=hashlib.sha256(rows.tobytes()).hexdigest(),
                distinct_scores=len(np.unique(rows[:, 2])), queries=queries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--rows", type=int, default=100000)
    parser.add_argument("--rounds", type=int, default=7)
    args = parser.parse_args()
    if args.rows < 2 * RUN or args.rounds < 5:
        parser.error(f"need at least {2 * RUN} rows and 5 rounds")
    binary = args.binary.resolve()
    report = dict(revision=os.getenv("RATTLE_REVISION"), host=os.getenv("RATTLE_HOST_ARCH"),
                  platform=platform.platform(), python=platform.python_version(),
                  numpy=np.__version__, pandas=pd.__version__, load_before=os.getloadavg(),
                  cpu=min(cpus), seed=SEED, run_length=RUN, threads=1,
                  warmups=WARMUPS, rounds=args.rounds,
                  binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                  driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    datasets = {}
    for name, rows in fixtures(args.rows):
        if name == "nullable":
            benchmark(binary, name, rows, 0)
            report["nullable_checks"] = 8
        else:
            datasets[name] = benchmark(binary, name, rows, args.rounds)
    report["datasets"] = datasets
    report["validated_queries"] = report["nullable_checks"] + sum(
        len(times) + WARMUPS for dataset in datasets.values()
        for query in dataset["queries"].values() for times in query["samples_ns"].values()
    )
    report["errors"] = 0  # Any failure above aborts before printing a report.
    report["load_after"] = os.getloadavg()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
