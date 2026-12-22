"""Compare prefix selection, grouped windows and typed JSON Lines on one Linux CPU."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import signal
import sys
import tempfile
import time

import scan  # Pin CPU and thread pools before loading data libraries.

SCRIPT = Path(__file__).resolve()
FILE = "events.jsonl"
SITES = ("Café", "東京", "A\nB", 'say "hi"', "🦀", "a\\b")
# Site cardinality and rolling width vary separately. Each site has four kinds.
WINDOWS = {"window": (32, 8), "window_many": (1024, 8), "window_wide": (32, 128)}
MODES = ("select", *WINDOWS, "jsonl")
ENGINES = ("rattle", "pandas", "polars")


def score(i):
    return i * 17 % 1009 + 1


def event(i):
    return (score(i) - 505 if i % 13 else None, SITES[i % len(SITES)] if i % 17 else None)


def fixture(rows, path=FILE):
    with open(path, "w", encoding="ascii") as f:
        for i in range(rows):
            value, label = event(i)
            print(json.dumps(dict(score=value, site=label), separators=(",", ":")), file=f)


def reference(mode, rows):
    """Return row count, primary checksum and auxiliary checks in protocol order."""
    main = a = b = c = 0
    if mode == "select":
        for i in range(rows):
            filled = score(i) if i % 13 else i * 29 % 1009 + 1
            if filled >= 500:
                main += filled * (1 + i % 997)
                a += filled
        return rows, main, [a]
    if mode == "jsonl":
        for i in range(rows):
            value, label = event(i)
            if value is not None:
                main += value
                a += 1
                b += value * (1 + i % 997)
            c += label is not None
        return rows, main, [a, b, c]
    sites, width = WINDOWS[mode]
    stride = sites * 4
    totals, rolling = [0] * stride, [0] * stride
    for i in range(rows):
        key, weight = i % stride, 1 + i % 997
        if i >= stride:
            main += score(i - stride) * weight
        else:
            a += 1
        totals[key] += score(i)
        b += totals[key] * weight
        rolling[key] += score(i)
        if i >= width * stride:
            rolling[key] -= score(i - width * stride)
        size = min(width, i // stride + 1)
        c += ((rolling[key] * 65536 + size // 2) // size) * weight
    return rows, main, [a, b, c]


def select_query(lib, pandas, i):
    values = score(i)
    if pandas:
        primary = lib.arrays.IntegerArray(values, i % 13 == 0)
    else:
        import polars.selectors as cs
        primary = lib.Series(values).set(lib.Series(i % 13 == 0), None)
    frame = lib.DataFrame(dict(id=i, v_score=primary, v_backup=i * 29 % 1009 + 1))
    start = time.perf_counter_ns()
    if pandas:
        selected = frame.filter(regex="^v_")
        filled = selected.v_score.fillna(selected.v_backup)
        result = filled.where(filled >= 500, 0)
    else:
        selected = frame.select(cs.starts_with("v_"))
        filled = selected.with_columns(v=lib.col("v_score").fill_null(lib.col("v_backup")))
        result = filled.select(lib.when(lib.col("v") >= 500).then(lib.col("v")).otherwise(0)).to_series()
    ns = time.perf_counter_ns() - start
    if list(selected.columns) != ["v_score", "v_backup"]:
        raise ValueError("prefix selection changed column order")
    output = result.to_numpy()
    return len(result), int(output @ (1 + i % 997)), [int(output.sum())], ns


def window_query(lib, pandas, i, mode):
    sites, width = WINDOWS[mode]
    frame = lib.DataFrame(dict(site=i % sites, kind=i // sites % 4, x=score(i)))
    keys = ["site", "kind"]
    start = time.perf_counter_ns()
    if pandas:
        grouped = frame.groupby(keys, sort=False)["x"]
        lag, total = grouped.shift(1), grouped.cumsum()
        avg = (grouped.rolling(width, min_periods=1).mean()
               .reset_index(level=[0, 1], drop=True).sort_index())
    else:
        x = lib.col("x")
        out = frame.select(x.shift(1).over(keys).alias("prev"),
                           x.cum_sum().over(keys).alias("total"),
                           x.rolling_mean(width, min_samples=1).over(keys).alias("avg"))
        lag, total, avg = out["prev"], out["total"], out["avg"]
    ns = time.perf_counter_ns() - start
    weights = 1 + i % 997
    missing = int(lag.isna().sum()) if pandas else lag.null_count()
    prev = lag.fillna(0) if pandas else lag.fill_null(0)
    fixed = (avg.to_numpy() * 65536 + 0.5).astype("int64")
    return (len(avg), int(prev.to_numpy().astype("int64") @ weights),
            [missing, int(total.to_numpy() @ weights), int(fixed @ weights)], ns)


def json_query(lib, pandas):
    start = time.perf_counter_ns()
    if pandas:
        frame = lib.read_json(FILE, lines=True,
                              dtype={"score": "Int64", "site": "string[pyarrow]"})
    else:
        frame = lib.read_ndjson(FILE, schema={"score": lib.Int64, "site": lib.String})
    values = frame["score"]
    count, total = int(values.count()), int(values.sum())
    ns = time.perf_counter_ns() - start
    weighted = labels = 0
    if pandas:
        records = zip(values.to_numpy(dtype=object, na_value=None),
                      frame["site"].to_numpy(dtype=object, na_value=None))
    else:
        records = frame.iter_rows()
    for i, (value, label) in enumerate(records):
        if (value, label) != event(i):
            raise ValueError(f"JSON row {i} changed")
        if value is not None:
            weighted += value * (1 + i % 997)
        labels += label is not None
    return len(frame), total, [count, weighted, labels], ns


def peer(mode, engine, rows):
    import numpy as np

    pandas = engine == "pandas"
    if pandas:
        scan.arrow()
        import pandas as lib
    else:
        import polars as lib
        if lib.thread_pool_size() != 1:
            raise RuntimeError("expected one Polars worker")
    if mode == "jsonl":
        return json_query(lib, pandas)
    i = np.arange(rows, dtype=np.int64)
    if mode == "select":
        return select_query(lib, pandas, i)
    return window_query(lib, pandas, i, mode)


def run_peer(mode, engine, rows):
    for turn in range(2):
        if turn and sys.stdin.readline() != "again\n":
            raise RuntimeError("missing repeat signal")
        count, check, details, ns = peer(mode, engine, rows)
        print(count, check, -1 if mode == "jsonl" else 0, ns)
        print(*(item for pair in enumerate(details) for item in pair), flush=True)


def sample(args, cwd, mode, engine, expected, nbytes):
    count, check, details = expected
    if engine == "rattle":
        cmd = [args.binary, mode, str(args.rows), str(args.batch)]
    else:
        cmd = [sys.executable, "-B", SCRIPT, "_peer", mode, engine, str(args.rows)]
    # The shared gate checks all (index, checksum) pairs on both calls.
    actual = scan.child(cmd, cwd, list(enumerate(details)))
    if actual[:3] != (count, check, nbytes):
        raise ValueError(f"{mode} {engine}: got {actual[:3]}, expected {(count, check, nbytes)}")
    if min(actual[3:]) <= 0:
        raise ValueError(f"{mode} {engine}: nonpositive time or RSS")
    return actual[3:]


def measure(args, cwd, mode, info):
    expected = reference(mode, args.rows)
    result = {}
    for engine in ENGINES:
        nbytes = 0
        if mode == "jsonl":
            nbytes = info["file_bytes"] if engine == "rattle" else None
        result[engine] = dict(count=expected[0], checksum=expected[1], checks=expected[2],
                              bytes_read=nbytes, samples_ns=[], first_ns=[], peak_rss_kib=[])
    for turn in range(-scan.WARMUPS, args.rounds):
        start = turn % len(ENGINES)
        for engine in ENGINES[start:] + ENGINES[:start]:
            record = result[engine]
            nbytes = record["bytes_read"]
            try:
                repeat, first, rss = sample(args, cwd, mode, engine, expected,
                                            -1 if nbytes is None else nbytes)
            except Exception as exc:
                exc.add_note(f"while checking {mode} {engine} round {turn}")
                raise
            if turn >= 0:
                record["samples_ns"].append(repeat)
                record["first_ns"].append(first)
                record["peak_rss_kib"].append(rss)
    for engine, record in result.items():
        elapsed = record["summary_ns"] = scan.summary(record["samples_ns"])
        record["summary_first_ns"] = scan.summary(record["first_ns"])
        peak = record["summary_rss_kib"] = scan.summary(record["peak_rss_kib"])
        print(f"{mode:12} {engine:7} {elapsed['median']/1e6:.3f} ms "
              f"[{elapsed['minimum']/1e6:.3f}, {elapsed['maximum']/1e6:.3f}] "
              f"RSS {peak['median']} KiB [{peak['minimum']}, {peak['maximum']}]",
              file=sys.stderr)
    return dict(**info, engines=result, validated_queries=2 * len(ENGINES) * (args.rounds + scan.WARMUPS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=Path("/query"))
    parser.add_argument("--rows", type=int, default=500_000)
    parser.add_argument("--batch", type=int, default=16_384)
    parser.add_argument("--rounds", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.rows <= 1_000_000 or min(args.batch, args.rounds) < 1:
        parser.error("require 1 <= rows <= 1000000 and positive batch and rounds")
    args.binary = args.binary.resolve(strict=True)
    signal.signal(signal.SIGALRM, scan.timeout)
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo")
                .read_text().splitlines() if line.startswith("model name")), "unknown")
    report = dict(
        revision=os.getenv("RATTLE_REVISION") or os.getenv("GITHUB_SHA"),
        run_id=os.getenv("GITHUB_RUN_ID"), host_arch=os.getenv("RATTLE_HOST_ARCH"),
        cpu=cpu, system=platform.system(), arch=platform.machine(), kernel=platform.release(),
        available_cpus=len(scan.CPUS), pinned_cpu=min(scan.CPUS), load_before=os.getloadavg(),
        python=platform.python_version(), binary_sha256=scan.digest(args.binary),
        driver_sha256=scan.digest(SCRIPT), scan_sha256=scan.digest(scan.SCRIPT),
        rows=args.rows, batch=args.batch, rounds=args.rounds, warmups=scan.WARMUPS, threads=1,
        timing="Fresh process per pair, first_ns then samples_ns. Excludes startup, imports, "
               "input generation, checksums, validation and output transfer.",
        rss="First-call Linux VmHWM in KiB including imports, input construction and validation.",
        validation="Weight each row i by 1+i%997. Check the indicated totals for both calls.",
    )
    for package in ("numpy", "pandas", "polars", "pyarrow"):
        report[package] = importlib.metadata.version(package)
    with tempfile.TemporaryDirectory() as cwd:
        path = Path(cwd, FILE)
        fixture(args.rows, path)
        report["select"] = measure(args, cwd, "select", dict(
            query="Select v_ columns, fill v_score from v_backup, keep values >=500 else zero.",
            validation="Weighted result and sum."))
        for mode, (sites, width) in WINDOWS.items():
            report[mode] = measure(args, cwd, mode, dict(
                query="Lag one, cumulative sum, partial trailing mean grouped by site and kind. "
                      "Rattle initializes state and updates a batch at a time. Peers use a full table.",
                groups=min(args.rows, sites * 4), width=width,
                validation="Weighted lag, missing lags, weighted cumulative sum, weighted mean "
                           "rounded to 1/65536 from integer sums and counts."))
        # Hash every byte before warmup to populate the filesystem cache.
        report["jsonl"] = measure(args, cwd, "jsonl", dict(
            query="Read typed JSON Lines, count valid scores and sum them.",
            file=FILE, file_bytes=path.stat().st_size, sha256=scan.digest(path),
            validation="Sum, valid count, weighted score, valid site count. Verify each decoded "
                       "score and site against the generator."))
    report["load_after"] = os.getloadavg()
    report["validated_queries"] = sum(report[k]["validated_queries"] for k in MODES)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if sys.argv[1:2] == ["_peer"]:
        run_peer(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    else:
        main()
