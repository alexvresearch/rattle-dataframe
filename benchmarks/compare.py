"""Measure materialized results on one Linux CPU. Abort on any mismatch."""
import argparse
import csv
import hashlib
import io
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Set CPU affinity before creating any library workers or child processes.
cpus = os.sched_getaffinity(0)
os.sched_setaffinity(0, {min(cpus)})
for var in ("POLARS_MAX_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
            "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"

import numpy as np
import pandas as pd
import polars as pl


SEED = 12345
KEYS = 1024


def fixture(size, key_count, stride, quoted):
    rng = np.random.default_rng(SEED)
    data = np.column_stack((rng.integers(key_count, size=size) * stride,
                            rng.integers(-1000, 1001, size=size)))
    buf = io.BytesIO()
    fmt = '"%d","%d"' if quoted else "%d,%d"
    np.savetxt(buf, data, fmt=fmt, header="key,value", comments="")
    return buf.getvalue()


def reference(raw, size, threshold):
    """Use Python integers and the standard CSV reader as an independent oracle."""
    records = csv.reader(io.StringIO(raw.decode("ascii")))
    if next(records) != ["key", "value"]:
        raise ValueError("unexpected header")
    parsed = np.empty((size, 2), dtype=np.int64)
    projected, totals = [], {}
    count = 0
    smallest, largest = float("inf"), float("-inf")
    for row in records:
        key, value = map(int, row)
        parsed[count] = (key, value)
        count += 1
        smallest = min(smallest, value)
        largest = max(largest, value)
        if value > threshold:
            projected.append(3 * value + key)
        totals[key] = totals.get(key, 0) + value
    if count != size:
        raise ValueError("unexpected CSV row count")
    total = sum(totals.values())
    summary = [[count, total / 16, smallest / 16, largest / 16, total / (16 * count)]]
    return (np.array(projected, dtype=np.int64).reshape(-1, 1),
            np.array(sorted(totals.items()), dtype=np.int64).reshape(-1, 2),
            np.array(summary, dtype=np.float64), parsed)


def pandas_read(raw):
    return pd.read_csv(io.BytesIO(raw), dtype={"key": "int64", "value": "int64"})


def polars_read(raw):
    return pl.read_csv(raw, schema={"key": pl.Int64, "value": pl.Int64})


def pandas_project(frame, threshold):
    rows = frame.loc[frame["value"] > threshold]
    return rows["value"] * 3 + rows["key"]


def polars_project(frame, threshold):
    return (frame.lazy().filter(pl.col("value") > threshold)
            .select(pl.col("value") * 3 + pl.col("key")).collect())


def pandas_sum(frame):
    return frame.groupby("key", sort=True, as_index=False)["value"].sum()


def polars_sum(frame):
    return (frame.lazy().group_by("key").agg(pl.col("value").sum())
            .sort("key").collect())


def pandas_summary(values):
    return values.count(), values.sum(), values.min(), values.max(), values.mean()


def polars_summary(frame):
    col = pl.col("value")
    return frame.select(count=col.count(), total=col.sum(), smallest=col.min(),
                        largest=col.max(), mean=col.mean())


def timed(fn, *args):
    start = time.perf_counter_ns()
    result = fn(*args)
    ns = time.perf_counter_ns() - start
    values = np.asarray([result]) if isinstance(result, tuple) else result.to_numpy()
    if values.ndim == 1:
        values = values[:, None]
    return ns, values


def rattle(proc, command, expected):
    proc.stdin.write(command.encode("ascii") + b"\n")
    proc.stdin.flush()
    header = proc.stdout.readline()
    if not header:
        raise RuntimeError(f"Rattle stopped while running {command}")
    ns, length = map(int, header.split())
    if length != expected.nbytes:
        raise ValueError(f"{command} returned {length} bytes, expected {expected.nbytes}")
    data = proc.stdout.read(length)
    return ns, np.frombuffer(data, dtype=expected.dtype.newbyteorder("<")).reshape(expected.shape)


def queries(proc, raw, size, threshold):
    pdf, pldf = pandas_read(raw), polars_read(raw)
    projected, totals, summary, parsed = reference(raw, size, threshold)
    yield "filter_project", projected, {
        "rattle_fused": lambda: rattle(proc, "fused", projected),
        "rattle_eager": lambda: rattle(proc, "eager", projected),
        "rattle_lazy": lambda: rattle(proc, "lazy", projected),
        "pandas": lambda: timed(pandas_project, pdf, threshold),
        "polars": lambda: timed(polars_project, pldf, threshold),
    }
    yield "csv_filter_project", projected, {
        "rattle_fused": lambda: rattle(proc, "csv_fused", projected),
        "pandas": lambda: timed(lambda: pandas_project(pandas_read(raw), threshold)),
        "polars": lambda: timed(lambda: polars_project(polars_read(raw), threshold)),
    }
    yield "group_sum", totals, {
        "rattle": lambda: rattle(proc, "group", totals),
        "rattle_generic": lambda: rattle(proc, "generic", totals),
        "pandas": lambda: timed(pandas_sum, pdf),
        "polars": lambda: timed(polars_sum, pldf),
    }
    yield "csv_read", parsed, {
        "rattle": lambda: rattle(proc, "read", parsed),
        "pandas": lambda: timed(pandas_read, raw),
        "polars": lambda: timed(polars_read, raw),
    }
    yield "csv_group_sum", totals, {
        "rattle": lambda: rattle(proc, "csv", totals),
        "pandas": lambda: timed(lambda: pandas_sum(pandas_read(raw))),
        "polars": lambda: timed(lambda: polars_sum(polars_read(raw))),
    }
    pd_values = pdf["value"] / 16.0
    pl_values = pldf.select(pl.col("value") / 16.0)
    yield "float_summary", summary, {
        "rattle": lambda: rattle(proc, "summary", summary),
        "rattle_pairwise": lambda: rattle(proc, "pairwise", summary),
        "pandas": lambda: timed(pandas_summary, pd_values),
        "polars": lambda: timed(polars_summary, pl_values),
    }


def checked(name, call, expected):
    ns, output = call()
    if ns <= 0:
        raise ValueError(f"{name} took {ns} ns, increase --sizes for clock resolution")
    np.testing.assert_array_equal(output, expected, strict=True, err_msg=name)
    return ns


def cpu_probe(proc, name, call, expected):
    # Separate diagnostic. Include conversion, IPC and validation here only.
    pid = proc.pid if name.startswith("rattle") else os.getpid()
    stat = Path(f"/proc/{pid}/stat")

    def cpu_ticks():
        fields = stat.read_text().rsplit(")", 1)[1].split()
        return int(fields[11]) + int(fields[12])

    before = cpu_ticks()
    start = time.perf_counter()
    count = 0
    while time.perf_counter() - start < 0.25:
        checked(name, call, expected)
        count += 1
    wall = time.perf_counter() - start
    return dict(calls=count, wall_s=wall, cpu_s=(cpu_ticks() - before) / os.sysconf("SC_CLK_TCK"))


def measure(proc, size, raw, rounds, threshold):
    results = {}
    for task, expected, jobs in queries(proc, raw, size, threshold):
        samples = {name: [] for name in jobs}
        names = list(jobs)
        for i in range(-2, rounds):
            offset = i % len(names)
            for name in names[offset:] + names[:offset]:
                ns = checked(name, jobs[name], expected)
                if i >= 0:
                    samples[name].append(ns)
        probes = {}
        for name, times in samples.items():
            print(f"{size:>8} {task:<16} {name:<13} "
                  f"{statistics.median(times)/1e6:.3f} ms "
                  f"[{min(times)/1e6:.3f}, {max(times)/1e6:.3f}]", file=sys.stderr)
            probes[name] = cpu_probe(proc, name, jobs[name], expected)
        results[task] = dict(output_rows=len(expected), samples_ns=samples, probes=probes)
    return dict(rows=size, csv_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                queries=results)


def benchmark(binary, size, args):
    raw = fixture(size, args.keys, args.key_stride, args.quoted)
    with tempfile.TemporaryDirectory() as directory:
        Path(directory, "data.csv").write_bytes(raw)
        with subprocess.Popen([binary], cwd=directory, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as proc:
            try:
                proc.stdin.write(f"{args.threshold}\n".encode("ascii"))
                result = measure(proc, size, raw, args.rounds, args.threshold)
                proc.stdin.close()
                if proc.wait(timeout=10):
                    raise RuntimeError(f"Rattle exited with status {proc.returncode}")
                return result
            finally:
                if proc.poll() is None:
                    proc.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=Path(".work/bench/query"))
    parser.add_argument("--sizes", type=int, nargs="+", default=[100_000, 1_000_000])
    parser.add_argument("--rounds", type=int, default=12)
    parser.add_argument("--keys", type=int, default=KEYS)
    parser.add_argument("--key-stride", type=int, default=1)
    parser.add_argument("--threshold", type=int, default=0,
                        help="keep rows with value strictly greater than this integer")
    parser.add_argument("--quoted", action="store_true", help="quote every numeric CSV field")
    args = parser.parse_args()
    if min(args.keys, args.key_stride) < 1 or args.keys * args.key_stride > 2**63 - 3001:
        parser.error("keys and stride must be positive and keep projected values in int64")
    if not -(2**63) <= args.threshold < 2**63:
        parser.error("threshold must fit in int64")
    if args.rounds < 1 or min(args.sizes) < 1:
        parser.error("rounds and row counts must be positive")
    if pl.thread_pool_size() != 1:
        raise RuntimeError("Polars must have exactly one worker")
    cpu = next((row.split(":", 1)[1].strip() for row in Path("/proc/cpuinfo")
                .read_text().splitlines() if row.startswith("model name")), "unknown")
    binary = args.binary.resolve(strict=True)
    report = dict(
        revision=os.getenv("RATTLE_REVISION") or os.getenv("GITHUB_SHA"),
        run_id=os.getenv("GITHUB_RUN_ID"), host_arch=os.getenv("RATTLE_HOST_ARCH"),
        cpu=cpu, system=platform.system(), arch=platform.machine(), kernel=platform.release(),
        available_cpus=len(cpus), pinned_cpu=min(cpus), load_before=os.getloadavg(),
        python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
        polars=pl.__version__, polars_threads=pl.thread_pool_size(),
        binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
        seed=SEED, keys=args.keys, key_stride=args.key_stride, quoted=args.quoted,
        rounds=args.rounds, warmups=2, threshold=args.threshold,
    )
    report["datasets"] = [benchmark(binary, size, args) for size in args.sizes]
    report["load_after"] = os.getloadavg()
    report["validated_queries"] = sum(
        len(times) + report["warmups"] + query["probes"][engine]["calls"]
        for dataset in report["datasets"]
        for query in dataset["queries"].values()
        for engine, times in query["samples_ns"].items()
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
