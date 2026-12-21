"""Run the filtered Parquet, batched group and string queries on one Linux CPU."""
import argparse
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import tempfile
import time

import scan  # Pins the process and worker pools before any data libraries load.

SCRIPT = Path(__file__).resolve()
FILE = "data.parquet"
LIMIT = 512
LABELS = ("  NORTH ", " South", " north bay ", " East ", "NORTH", "West", " South ", "Northeast ")
ENGINES = {
    "file": ("rattle_full", "rattle_visit", "rattle_lazy", "pandas", "polars"),
    "group": ("rattle_concat", "rattle_report", "pandas", "polars"),
    "text": ("rattle_utf8", "rattle_category", "pandas", "polars"),
}


def fixture(rows, batch):
    """Generate the file in a separate process and predict exact native read sizes."""
    pa = scan.arrow()
    import numpy as np
    import pyarrow.parquet as pq

    i = np.arange(rows, dtype=np.int64)
    table = pa.table(dict(id=i, score=i * 17 % 1009 + 1, pad1=i, pad2=i, pad3=i, pad4=i))
    pq.write_table(table, FILE, row_group_size=batch, compression="NONE",
                   use_dictionary=False, write_statistics=True, data_page_version="1.0")
    meta = pq.read_metadata(FILE)
    # Two magic markers, footer length, footer, then id + score chunks covering the limit.
    start = rows // 2
    groups = range(start // batch, (start + LIMIT - 1) // batch + 1)
    chunks = sum(meta.row_group(g).column(c).total_compressed_size
                 for g in groups for c in (0, 1))
    return dict(file=FILE, file_bytes=Path(FILE).stat().st_size, row_groups=meta.num_row_groups,
                projected_groups=len(groups), projected_bytes=12 + meta.serialized_size + chunks)


def file_query(lib, engine, rows):
    lo, hi = rows // 2, 3 * rows // 4
    if engine == "pandas":
        import pyarrow.parquet

        start = time.perf_counter_ns()
        frame = lib.read_parquet(FILE, columns=["score"], engine="pyarrow", use_threads=False,
                                 filters=[("id", ">=", lo), ("id", "<", hi)]).head(LIMIT)
    else:
        start = time.perf_counter_ns()
        frame = (lib.scan_parquet(FILE, parallel="none")
                 .filter((lib.col("id") >= lo) & (lib.col("id") < hi))
                 .select("score").head(LIMIT).collect())
    elapsed = time.perf_counter_ns() - start
    if list(frame.columns) != ["score"]:
        raise ValueError(f"unexpected columns: {frame.columns}")
    scores = frame["score"].to_list()
    return (len(scores), sum(scores), -1, elapsed), [(x,) for x in scores]


def peer(engine, kind, rows, batch):
    if engine == "pandas":
        scan.arrow()
        import pandas as lib
    else:
        import polars as lib

        if lib.thread_pool_size() != 1:
            raise RuntimeError("Polars must have exactly one worker")
    if kind == "file":
        return file_query(lib, engine, rows)
    if kind == "group":
        return group_query(lib, engine, rows, batch)
    return text_query(lib, engine, rows)


def group_inputs(lib, engine, rows, batch):
    import numpy as np

    i = np.arange(rows, dtype=np.int64)
    score, missing = i * 17 % 1009 + 1, i % 13 == 0
    if engine == "pandas":
        value = lib.arrays.IntegerArray(score, missing)
    else:
        value = lib.Series(score).set(lib.Series(missing), None)
    frame = lib.DataFrame(dict(station=i % 31, kind=i // 31 % 7, score=value))
    return [frame[offset:offset + batch] for offset in range(0, rows, batch)]


def group_query(lib, engine, rows, batch):
    inputs = group_inputs(lib, engine, rows, batch)
    keys = ["station", "kind"]
    if engine == "pandas":
        start = time.perf_counter_ns()
        output = (lib.concat(inputs, ignore_index=True).groupby(keys, sort=False)["score"]
                  .agg(["sum", "count", "mean"]).reset_index())
        elapsed = time.perf_counter_ns() - start
        records = output.itertuples(index=False, name=None)
    else:
        start = time.perf_counter_ns()
        value = lib.col("score")
        output = (lib.concat(inputs).group_by(keys, maintain_order=True)
                  .agg(value.sum(), value.count().alias("count"), value.mean().alias("mean")))
        elapsed = time.perf_counter_ns() - start
        records = output.iter_rows()
    values = [(int(s), int(k), int(total), int(n), float(mean)) for s, k, total, n, mean in records]
    return (len(values), sum(r[2] for r in values), 0, elapsed), values


def text_query(lib, engine, rows):
    import numpy as np

    i = np.arange(rows, dtype=np.int64)
    codes, missing = i % len(LABELS), i % 13 == 0
    if engine == "pandas":
        labels = lib.Series(LABELS, dtype="string[pyarrow]").take(codes).reset_index(drop=True)
        labels = labels.mask(missing)
        del i, codes, missing
        start = time.perf_counter_ns()
        matches = labels.str.strip().str.lower().str.startswith("north", na=False)
        hits = np.flatnonzero(matches.to_numpy(dtype=bool))
    else:
        labels = lib.Series(LABELS).gather(codes).set(lib.Series(missing), None)
        del i, codes, missing
        start = time.perf_counter_ns()
        matches = labels.str.strip_chars().str.to_lowercase().str.starts_with("north")
        hits = matches.arg_true().cast(lib.Int64)
    count, check = len(hits), int(hits.sum())
    elapsed = time.perf_counter_ns() - start
    return (count, check, 0, elapsed), []


def oracle(kind, rows):
    """Calculate exact integer answers independently of the DataFrame libraries."""
    if kind == "file":
        first = rows // 2
        scores = [(i * 17 % 1009 + 1,) for i in range(first, first + LIMIT)]
        return LIMIT, sum(x for x, in scores), scores
    if kind == "group":
        totals = {}
        for i in range(rows):
            key = i % 31, i // 31 % 7
            group = totals.setdefault(key, [0, 0])
            if i % 13:
                group[0] += i * 17 % 1009 + 1
                group[1] += 1
        records = [(*key, total, n, total / n) for key, (total, n) in totals.items()]
        return len(records), sum(r[2] for r in records), records
    matches = [label.strip().lower().startswith("north") for label in LABELS]
    count = check = 0
    for i in range(rows):
        if i % 13 and matches[i % len(matches)]:
            count += 1
            check += i
    return count, check, []


def verify(stream, kind, expected, nbytes):
    count, check, records = expected
    header = stream.readline(256)
    if not header.endswith(b"\n"):
        raise RuntimeError(f"missing or incomplete {kind} result: {header!r}")
    *actual, ns = map(int, header.split())
    if actual != [count, check, nbytes] or ns <= 0:
        raise ValueError(f"{kind} got {header!r}, expected {count} {check} {nbytes} and positive ns")
    for index, row in enumerate(records):
        line = stream.readline(256)
        fields = line.split()
        if not line.endswith(b"\n") or len(fields) != len(row):
            raise ValueError(f"{kind} invalid row {index}: {line!r}")
        if kind == "group":
            mean = float(fields.pop())
            if not math.isclose(mean, row[-1], rel_tol=1e-12):
                raise ValueError(f"{kind} mean {index}: {mean}, expected {row[-1]}")
        if tuple(map(int, fields)) != row[:len(fields)]:
            raise ValueError(f"{kind} row {index}: {line!r}, expected {row}")
    return ns


def sample(binary, cwd, kind, engine, rows, batch, expected, nbytes):
    if engine.startswith("rattle_"):
        cmd = [binary, f"{kind}_{engine.removeprefix('rattle_')}"]
    else:
        cmd = [sys.executable, "-B", SCRIPT, "_peer", engine, kind]
    cmd.extend((str(rows), str(batch)))
    with subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        signal.alarm(120)
        try:
            first = verify(proc.stdout, kind, expected, nbytes)
            status = Path(f"/proc/{proc.pid}/status").read_text().splitlines()
            rss = int(next(line.split()[1] for line in status if line.startswith("VmHWM:")))
            if rss <= 0:
                raise ValueError(f"{kind} {engine} invalid VmHWM: {rss}")
            proc.stdin.write(b"again\n")
            proc.stdin.close()
            repeat = verify(proc.stdout, kind, expected, nbytes)
            if proc.stdout.read(1) or proc.wait():
                raise RuntimeError(f"{cmd} produced extra data or exited with {proc.returncode}")
            return repeat, first, rss
        finally:
            signal.alarm(0)
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def run_peer(engine, kind, rows, batch):
    for turn in range(2):
        if turn and sys.stdin.readline() != "again\n":
            raise RuntimeError("missing repeat signal")
        header, data = peer(engine, kind, rows, batch)
        print(*header)
        for row in data:
            print(*row)
        sys.stdout.flush()


def measure(args, cwd, kind, info):
    expected = oracle(kind, args.rows)
    if kind == "group":
        info["group_count"] = expected[0]
    engines = ENGINES[kind]
    result = {}
    for engine in engines:
        nbytes = 0
        if kind == "file":
            nbytes = None
            if engine.startswith("rattle_"):
                nbytes = info["file_bytes" if engine == "rattle_full" else "projected_bytes"]
        result[engine] = dict(count=expected[0], checksum=expected[1], bytes_read=nbytes,
                              samples_ns=[], first_ns=[], peak_rss_kib=[])
    for turn in range(-scan.WARMUPS, args.rounds):
        start = turn % len(engines)
        for engine in engines[start:] + engines[:start]:
            record = result[engine]
            nbytes = record["bytes_read"]
            try:
                repeat, first, rss = sample(args.binary, cwd, kind, engine, args.rows, args.batch,
                                            expected, -1 if nbytes is None else nbytes)
            except Exception as exc:
                exc.add_note(f"while checking {kind} {engine} round {turn}")
                raise
            if turn >= 0:
                record["samples_ns"].append(repeat)
                record["first_ns"].append(first)
                record["peak_rss_kib"].append(rss)
    for engine, record in result.items():
        elapsed = record["summary_ns"] = scan.summary(record["samples_ns"])
        record["summary_first_ns"] = scan.summary(record["first_ns"])
        peak = record["summary_rss_kib"] = scan.summary(record["peak_rss_kib"])
        print(f"{kind:6} {engine:16} {elapsed['median']/1e6:.3f} ms "
              f"[{elapsed['minimum']/1e6:.3f}, {elapsed['maximum']/1e6:.3f}] "
              f"RSS {peak['median']} KiB [{peak['minimum']}, {peak['maximum']}] "
              f"bytes {record['bytes_read']}", file=sys.stderr)
    return dict(**info, engines=result, slower_than_pandas=scan.slower_than_pandas(result),
                validated_queries=2 * len(engines) * (args.rounds + scan.WARMUPS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=Path("/query"))
    parser.add_argument("--rows", type=int, default=500_000)
    parser.add_argument("--batch", type=int, default=16_384)
    parser.add_argument("--rounds", type=int, default=8)
    args = parser.parse_args()
    if not 10_000 <= args.rows <= 1_000_000 or min(args.rounds, args.batch) < 1:
        parser.error("require 10000 <= rows <= 1000000 and positive rounds and batch")
    if (args.rows + args.batch - 1) // args.batch > 16_384 // 6:
        parser.error("the six-column Parquet reader permits at most 2730 row groups")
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
        timing="Fresh child per pair, first_ns then samples_ns. Excludes process startup, "
               "imports, input preparation, output validation and IPC.",
        rss="Linux VmHWM in KiB through first result, including startup, imports and inputs.",
        bytes="Bytes returned by native reads. File peers uninstrumented (null).",
        fixture="i=0..rows-1. id=pad1=pad2=pad3=pad4=i, score=i*17%1009+1, station=i%31, "
                "kind=i//31%7, label=labels[i%8]. Group scores and text labels null when i%13==0.",
    )
    for package in ("numpy", "pandas", "polars", "pyarrow"):
        report[package] = importlib.metadata.version(package)
    with tempfile.TemporaryDirectory() as cwd:
        out = subprocess.check_output([sys.executable, "-B", SCRIPT, "_fixture",
                                       str(args.rows), str(args.batch)], cwd=cwd, timeout=180)
        file = json.loads(out)
        # Stream the complete input through the filesystem cache before warmup.
        file["sha256"] = scan.digest(Path(cwd, FILE))
        file["query"] = "Open, filter N//2 <= id < 3*N//4, project score and return first 512."
        report["file"] = measure(args, cwd, "file", file)
        report["group"] = measure(args, cwd, "group", dict(
            query="Sum, valid count and mean from nullable Int64 scores grouped by station and kind. "
                  "Includes concat except for incremental Rattle.",
            batches=file["row_groups"]))
        report["text"] = measure(args, cwd, "text", dict(
            query="Trim and lowercase nullable labels. Count north prefixes and sum matched row indices. "
                  "Rattle categories pre-encoded. pandas uses string[pyarrow].",
            labels=LABELS))
    report["load_after"] = os.getloadavg()
    report["validated_queries"] = sum(report[kind]["validated_queries"] for kind in ENGINES)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if sys.argv[1:2] == ["_peer"]:
        run_peer(*sys.argv[2:4], *map(int, sys.argv[4:]))
    elif sys.argv[1:2] == ["_fixture"]:
        print(json.dumps(fixture(*map(int, sys.argv[2:]))))
    else:
        main()
