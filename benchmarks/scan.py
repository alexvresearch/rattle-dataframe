"""Measure file scans and in-memory monthly reports in fresh Linux processes."""
import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

CPUS = os.sched_getaffinity(0)
os.sched_setaffinity(0, {min(CPUS)})
for var in ("POLARS_MAX_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "ARROW_IO_THREADS"):
    os.environ[var] = "1"

SCRIPT = Path(__file__).resolve()
FILES = {"csv": "data.csv", "ipc": "data.arrows", "parquet": "data.parquet"}
ENGINES = ("rattle_full", "rattle_scan", "rattle_first", "pandas", "polars")
REPORT_ENGINES = ("rattle_rows", "rattle_named", "pandas", "polars")
EPOCH = date(1970, 1, 1)
WARMUPS = 1


def arrow():
    import pyarrow as pa

    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    if pa.cpu_count() != 1 or pa.io_thread_count() != 1:
        raise RuntimeError("Arrow must have exactly one worker per pool")
    return pa


def fixture(rows, batch):
    """Keep imports and fixture allocations out of the coordinator process."""
    pa = arrow()
    import numpy as np
    import pyarrow.parquet as pq

    i = np.arange(rows, dtype=np.int64)
    ids, scores = i + 1, (i * 17) % 1009 + 1
    table = pa.table({"id": ids, "score": scores})
    np.savetxt(FILES["csv"], np.column_stack((ids, scores)), fmt="%d,%d",
               header="id,score", comments="")
    with pa.ipc.new_stream(FILES["ipc"], table.schema) as writer:
        writer.write_table(table, max_chunksize=batch)
    pq.write_table(table, FILES["parquet"], row_group_size=batch, compression="NONE",
                   use_dictionary=False, data_page_version="1.0")


def file_query(engine, kind, verify=False):
    path = FILES[kind]
    if engine == "pandas":
        pa = arrow()
        import pandas as pd
        import pyarrow.parquet

        def read():
            if kind == "csv":
                return pd.read_csv(path, dtype={"id": "int64", "score": "int64"})
            if kind == "parquet":
                return pd.read_parquet(path, engine="pyarrow", use_threads=False)
            with open(path, "rb") as stream, pa.ipc.open_stream(stream) as reader:
                return reader.read_all().to_pandas(use_threads=False)
    else:
        import polars as pl

        if pl.thread_pool_size() != 1:
            raise RuntimeError("Polars must have exactly one worker")

        def read():
            if kind == "csv":
                return pl.read_csv(path, schema={"id": pl.Int64, "score": pl.Int64})
            if kind == "parquet":
                return pl.read_parquet(path, parallel="none")
            return pl.read_ipc_stream(path)

    start = time.perf_counter_ns()
    frame = read()
    count, total = len(frame), int(frame["score"].sum())
    ns = time.perf_counter_ns() - start
    if list(frame.columns) != ["id", "score"]:
        raise ValueError(f"unexpected columns: {frame.columns}")
    if verify and kind in ("ipc", "parquet"):
        import numpy as np

        for start_row in range(0, count, 16384):
            pos = np.arange(start_row, min(start_row + 16384, count), dtype=np.int64)
            for name, expected in (("id", pos + 1), ("score", (pos * 17) % 1009 + 1)):
                actual = frame[name][start_row:start_row + len(pos)].to_numpy()
                if not np.array_equal(actual, expected):
                    raise ValueError(f"{kind} {engine} {name} differs at block {start_row}")
    return count, total, -1, ns


def report_query(engine, rows):
    import numpy as np

    i = np.arange(rows, dtype=np.int64)
    days = ((i % 1461) - 730).astype(np.int32)
    score = (i * 17) % 1009 + 1
    hours = 1 << (i % 3)
    if engine == "pandas":
        arrow()
        import pandas as pd

        frame = pd.DataFrame({"day": days.astype("datetime64[D]"), "score": score, "hours": hours})
        del i, days, score, hours
        start = time.perf_counter_ns()
        rate = frame["score"] / frame["hours"]
        keep = rate >= 100
        month = frame.loc[keep, "day"].dt.to_period("M")
        result = rate[keep].groupby(month, sort=False).sum()
        ns = time.perf_counter_ns() - start
        records = ((period.start_time.date(), total) for period, total in result.items())
    else:
        import polars as pl

        if pl.thread_pool_size() != 1:
            raise RuntimeError("Polars must have exactly one worker")
        frame = pl.DataFrame({"day": pl.Series(days).cast(pl.Date), "score": score, "hours": hours})
        del i, days, score, hours
        start = time.perf_counter_ns()
        result = (frame.lazy()
                  .with_columns(rate=pl.col("score") / pl.col("hours"))
                  .filter(pl.col("rate") >= 100)
                  .group_by(pl.col("day").dt.truncate("1mo"))
                  .agg(pl.col("rate").sum()).collect())
        ns = time.perf_counter_ns() - start
        records = result.iter_rows()
    values = [((day - EPOCH).days, total * 4) for day, total in records]
    if any(total != int(total) for _, total in values):
        raise ValueError("monthly result is not a multiple of one quarter")
    checksum = sum((key + 1000) * int(total) for key, total in values)
    return (len(values), checksum, 0, ns), values


def report_oracle(rows):
    """Calendar arithmetic and exact quarter-units, independent of peer APIs."""
    months = [((EPOCH + timedelta(days=d)).replace(day=1) - EPOCH).days
              for d in range(-730, 731)]
    totals = {}
    for i in range(rows):
        quarters = ((i * 17 % 1009) + 1) * 4 // (1 << (i % 3))
        if quarters >= 400:
            key = months[i % len(months)]
            totals[key] = totals.get(key, 0) + quarters
    return len(totals), sum((key + 1000) * total for key, total in totals.items()), sorted(totals.items())


def digest(path):
    with open(path, "rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def oracle(rows):
    return rows, sum(1 + (i * 17) % 1009 for i in range(rows))


def timeout(signum, frame):
    raise TimeoutError("query exceeded 120 seconds")


def verify_months(stream, expected):
    if expected is None:
        return
    fields = list(map(int, stream.readline(4096).split()))
    if len(fields) != 2 * len(expected) or sorted(zip(fields[::2], fields[1::2])) != expected:
        raise ValueError("monthly keys or totals differ from the calendar reference")


def child(cmd, cwd, months):
    with subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        signal.alarm(120)
        try:
            line = proc.stdout.readline(256)
            if not line.endswith(b"\n"):
                raise RuntimeError(f"{cmd} gave no complete response: {line!r}")
            count, total, nbytes, first_ns = map(int, line.split())
            verify_months(proc.stdout, months)
            status = Path(f"/proc/{proc.pid}/status").read_text().splitlines()
            rss = int(next(line.split()[1] for line in status if line.startswith("VmHWM:")))
            proc.stdin.write(b"again\n")
            proc.stdin.close()
            again = proc.stdout.readline(256)
            count2, total2, nbytes2, ns = map(int, again.split())
            verify_months(proc.stdout, months)
            if (count, total, nbytes) != (count2, total2, nbytes2):
                raise ValueError(f"{cmd} changed outputs between calls")
            if proc.stdout.read() or proc.wait():
                raise RuntimeError(f"{cmd} produced extra data or exited with {proc.returncode}")
            return count, total, nbytes, ns, first_ns, rss
        finally:
            signal.alarm(0)
            if proc.poll() is None:
                proc.kill()


def sample(binary, cwd, kind, engine, batch, size, expected, months):
    native = engine.startswith("rattle_")
    if native:
        cmd = [binary, f"{kind}_{engine.removeprefix('rattle_')}", str(batch)]
    else:
        cmd = [sys.executable, "-B", SCRIPT, "_peer", engine, kind, str(batch)]
    count, total, nbytes, ns, first_ns, rss = child(cmd, cwd, months)
    tag = f"{kind} {engine}"
    if (count, total) != expected:
        raise ValueError(f"{tag} returned {(count, total)}, expected {expected}")
    if min(ns, first_ns, rss) <= 0:
        raise ValueError(f"{tag} invalid timing or RSS: {ns} ns, {rss} KiB")
    if native:
        if kind == "report":
            if nbytes != 0:
                raise ValueError(f"{tag} unexpected byte count")
        elif nbytes <= 0 or nbytes > size:
            raise ValueError(f"{tag} read {nbytes} bytes from a {size}-byte file")
        if engine == "rattle_full" or (engine in ("rattle_scan", "rattle_collect", "rattle_integer") and kind != "parquet"):
            if nbytes != size:
                raise ValueError(f"{tag} read {nbytes} bytes instead of {size}")
    elif nbytes != (0 if kind == 'report' else -1):
        raise ValueError(f"{tag} unexpected byte count")
    return ns, first_ns, rss, nbytes if native or kind == 'report' else None


def summary(values):
    return dict(median=statistics.median(values), minimum=min(values), maximum=max(values))


def slower_than_pandas(results):
    median = results["pandas"]["summary_ns"]["median"]
    return [name for name, data in results.items()
            if (name == "rattle" or name.startswith("rattle_")) and name != "rattle_first"
            and data["summary_ns"]["median"] > median]


def measure(binary, directory, kind, rows, batch, rounds):
    if kind == "report":
        engines, arg, size = REPORT_ENGINES, rows, 0
        count, checksum, months = report_oracle(rows)
        full = count, checksum
        info = dict(input="Date32 and two i64 columns in memory, rate >= 100, monthly sum")
    else:
        months = None
        engines = ENGINES if kind == "csv" else (*ENGINES, "rattle_collect")
        if kind == "ipc":
            engines = (*engines, "rattle_integer")
        arg = batch
        path = Path(directory, FILES[kind])
        size = path.stat().st_size
        # Hashing streams the full input through the OS page cache before warmup.
        info = dict(file=path.name, file_bytes=size, sha256=digest(path))
        full, first = oracle(rows), oracle(min(rows, batch))
    results = {}
    for engine in engines:
        count, total = first if engine == "rattle_first" else full
        record = dict(count=count, samples_ns=[], first_ns=[], peak_rss_kib=[])
        record["checksum" if kind == "report" else "sum_score"] = total
        results[engine] = record
    for turn in range(-WARMUPS, rounds):
        start = turn % len(engines)
        for engine in engines[start:] + engines[:start]:
            record = results[engine]
            expected = first if engine == "rattle_first" else full
            ns, first_ns, rss, nbytes = sample(binary, directory, kind, engine, arg, size, expected, months)
            if record.setdefault("bytes_read", nbytes) != nbytes:
                raise ValueError(f"{kind} {engine} inconsistent byte counts")
            if turn >= 0:
                record["samples_ns"].append(ns)
                record["first_ns"].append(first_ns)
                record["peak_rss_kib"].append(rss)
    for engine, record in results.items():
        elapsed = record["summary_ns"] = summary(record["samples_ns"])
        record["summary_first_ns"] = summary(record["first_ns"])
        peak = record["summary_rss_kib"] = summary(record["peak_rss_kib"])
        print(f"{kind:7} {engine:13} {elapsed['median']/1e6:.3f} ms "
              f"[{elapsed['minimum']/1e6:.3f}, {elapsed['maximum']/1e6:.3f}] "
              f"RSS {peak['median']} KiB [{peak['minimum']}, {peak['maximum']}] "
              f"bytes {record['bytes_read']}", file=sys.stderr)
    return dict(**info, engines=results, slower_than_pandas=slower_than_pandas(results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=Path("/query"))
    parser.add_argument("--rows", type=int, default=500_000)
    parser.add_argument("--batch", type=int, default=16_384)
    parser.add_argument("--rounds", type=int, default=8)
    args = parser.parse_args()
    if min(args.rows, args.batch, args.rounds) < 1 or args.batch > 64 * 1024**2:
        parser.error("rows, batch and rounds must be positive, batch <= 67108864")
    if args.rows > 4_194_304 or (args.rows + args.batch - 1) // args.batch > 8192:
        parser.error("the two-column eager Parquet baseline allows 4194304 rows and 8192 groups")
    binary = args.binary.resolve(strict=True)
    signal.signal(signal.SIGALRM, timeout)
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo")
                .read_text().splitlines() if line.startswith("model name")), "unknown")
    report = dict(
        revision=os.getenv("RATTLE_REVISION") or os.getenv("GITHUB_SHA"),
        run_id=os.getenv("GITHUB_RUN_ID"), host_arch=os.getenv("RATTLE_HOST_ARCH"),
        cpu=cpu, system=platform.system(), arch=platform.machine(), kernel=platform.release(),
        available_cpus=len(CPUS), pinned_cpu=min(CPUS), load_before=os.getloadavg(),
        python=platform.python_version(), binary_sha256=digest(binary), driver_sha256=digest(SCRIPT),
        rows=args.rows, batch=args.batch, rounds=args.rounds, warmups=WARMUPS,
        timing="Fresh child for each pair, first_ns then samples_ns in the same process. Files: open, read and sum score with warm filesystem cache. "
               "IPC and Parquet materializations live through the timestamp and are checked row by row after the repeat. Report: derive rate, filter and sum by month from an in-memory table. "
               "Excludes process startup, imports, input generation, checksums and IPC.",
        rss="Linux VmHWM in KiB for the child through the first call, including startup, inputs and imports.",
        bytes="Bytes returned by Rattle input reads including read-ahead, null for file peers.",
        fixture="i=0..rows-1, id=i+1, score=(i*17)%1009+1. Int64, no nulls.",
        threads=1,
    )
    for package in ("numpy", "pandas", "polars", "pyarrow"):
        report[package] = importlib.metadata.version(package)
    with tempfile.TemporaryDirectory() as directory:
        subprocess.run([sys.executable, "-B", SCRIPT, "_fixture", str(args.rows),
                        str(args.batch)], cwd=directory, check=True, timeout=180)
        report["formats"] = {fmt: measure(binary, directory, fmt, args.rows, args.batch,
                                          args.rounds) for fmt in FILES}
        report["report"] = measure(binary, directory, "report", args.rows, args.batch, args.rounds)
    report["load_after"] = os.getloadavg()
    jobs = sum(len(item["engines"]) for item in report["formats"].values()) + len(REPORT_ENGINES)
    report["validated_queries"] = 2 * jobs * (args.rounds + WARMUPS)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if sys.argv[1:2] == ["_fixture"]:
        fixture(int(sys.argv[2]), int(sys.argv[3]))
    elif sys.argv[1:2] == ["_peer"]:
        engine, kind, size = sys.argv[2:]
        def query(verify=False):
            if kind == "report":
                header, values = report_query(engine, int(size))
                print(*header)
                print(*(int(n) for pair in values for n in pair), flush=True)
            else:
                print(*file_query(engine, kind, verify), flush=True)

        query()
        if sys.stdin.readline():
            query(verify=True)
    else:
        main()
