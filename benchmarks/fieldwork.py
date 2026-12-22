"""Time the public examples and verify every group against the original records."""
import argparse
from collections import defaultdict
import csv
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import scan  # Set affinity and worker limits before importing any engine.

DATA = Path("/data")
PENGUINS = DATA / "penguins.csv"
ZONES = DATA / "taxi_zone_lookup.csv"
RAW = [DATA / f"green_tripdata_2024-{month}.parquet" for month in ("01", "02")]
TRIPS = [p.with_suffix(".snappy.parquet") for p in RAW]
COLUMNS = ["PULocationID", "trip_distance", "passenger_count"]
KEYS = {"penguins": ["species", "island"], "trips": ["borough"]}


def reference(case):
    """Row-at-a-time oracle. Read the original Zstd files instead of the benchmark copies."""
    groups = defaultdict(list)
    if case == "penguins":
        with PENGUINS.open(newline="") as source:
            for row in csv.DictReader(source):
                grams = row["body_mass_g"]
                groups[row["species"], row["island"]].append(None if grams in ("", "NA") else int(grams))
        result = []
        for (species, island), rows in groups.items():
            values = [v for v in rows if v is not None]
            result.append(dict(species=species, island=island, birds=len(rows), weighed=len(values),
                               min_g=min(values, default=None), max_g=max(values, default=None),
                               mean_g=sum(values) / len(values) if values else None))
        return sum(map(len, groups.values())), result
    import pyarrow.parquet as pq

    with ZONES.open(newline="") as source:
        zones = {}
        for row in csv.DictReader(source):
            key = int(row["LocationID"])
            if key in zones:
                raise ValueError(f"duplicate LocationID {key}")
            zones[key] = row["Borough"]
    n = 0
    for path in RAW:
        for row in pq.read_table(path, columns=COLUMNS).to_pylist():
            n += 1
            if (row["trip_distance"] or 0) > 0:
                groups[zones.get(row["PULocationID"])].append(row)
    return n, [dict(borough=b, trips=len(rows),
                    reported=sum(r["passenger_count"] is not None for r in rows),
                    mean_miles=math.fsum(r["trip_distance"] for r in rows) / len(rows),
                    max_miles=max(r["trip_distance"] for r in rows))
               for b, rows in groups.items()]


def pandas_report(pd, case):
    if case == "penguins":
        birds = pd.read_csv(PENGUINS, keep_default_na=False, na_values={"body_mass_g": ["NA", ""]})
        return birds.groupby(KEYS[case], sort=False, dropna=False, as_index=False).agg(
            birds=("body_mass_g", "size"), weighed=("body_mass_g", "count"),
            min_g=("body_mass_g", "min"), mean_g=("body_mass_g", "mean"),
            max_g=("body_mass_g", "max"))
    zones = pd.read_csv(ZONES, keep_default_na=False, usecols=["LocationID", "Borough"]).rename(
        columns={"LocationID": "PULocationID", "Borough": "borough"})
    trips = pd.concat([pd.read_parquet(f, columns=COLUMNS) for f in TRIPS], ignore_index=True)
    joined = trips[trips.trip_distance > 0].merge(zones, how="left", on="PULocationID", validate="m:1")
    return joined.groupby("borough", dropna=False, sort=False, as_index=False).agg(
        trips=("trip_distance", "size"), reported=("passenger_count", "count"),
        mean_miles=("trip_distance", "mean"), max_miles=("trip_distance", "max"))


def polars_report(pl, case):
    if case == "penguins":
        weight = pl.col("body_mass_g")
        return (pl.scan_csv(PENGUINS, null_values={"body_mass_g": "NA"})
                .group_by(KEYS[case]).agg(birds=pl.len(), weighed=weight.count(),
                    min_g=weight.min(), mean_g=weight.mean(), max_g=weight.max()).collect())
    zones = (pl.scan_csv(ZONES, schema_overrides={"LocationID": pl.Int32})
             .select(PULocationID=pl.col("LocationID"), borough=pl.col("Borough")))
    return (pl.scan_parquet(TRIPS).filter(pl.col("trip_distance") > 0)
            .join(zones, how="left", on="PULocationID", validate="m:1")
            .group_by("borough").agg(trips=pl.len(), reported=pl.col("passenger_count").count(),
                                     mean_miles=pl.col("trip_distance").mean(),
                                     max_miles=pl.col("trip_distance").max()).collect())


def peer(engine, case):
    scan.arrow()
    if engine == "pandas":
        import pandas as pd
        query = lambda: pandas_report(pd, case)
    else:
        import polars as pl
        query = lambda: polars_report(pl, case)
    for i in range(2):
        if i:
            input()
        start = time.perf_counter_ns()
        frame = query()
        elapsed = time.perf_counter_ns() - start
        rows = frame.to_dict("records") if engine == "pandas" else frame.to_dicts()
        print(len(rows), elapsed)
        for row in rows:
            print(json.dumps(row, allow_nan=False))
        sys.stdout.flush()
        del frame, rows


def check(case, rows, expected):
    def key(row):
        return tuple(row[k] for k in KEYS[case])
    actual = {key(r): r for r in rows}
    if len(actual) != len(rows) or len(rows) != len(expected):
        raise ValueError(f"wrong or repeated groups: {rows}")
    for want in expected:
        got = actual[key(want)]
        if got.keys() != want.keys():
            raise ValueError(f"wrong columns: {got}")
        for k, v in want.items():
            if isinstance(v, float):
                if math.isclose(v, got[k], rel_tol=1e-12, abs_tol=1e-12):
                    continue
            elif v == got[k]:
                continue
            raise ValueError(f"{k}: {got} differs from {want}")


def sample(binary, engine, case, expected):
    command = ([binary, case] if engine == "rattle" else
               [sys.executable, "-B", __file__, "_peer", engine, case])
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        signal.alarm(120)
        try:
            times = []
            for i in range(2):
                if i:
                    proc.stdin.write(b"again\n")
                    proc.stdin.close()
                count, elapsed = map(int, proc.stdout.readline(128).split())
                if count != len(expected) or elapsed <= 0:
                    raise ValueError(f"{command} returned {count} groups in {elapsed} ns")
                check(case, [json.loads(proc.stdout.readline(4096)) for _ in range(count)], expected)
                times.append(elapsed)
                if not i:
                    status = Path(f"/proc/{proc.pid}/status").read_text().splitlines()
                    rss = int(next(line.split()[1] for line in status if line.startswith("VmHWM:")))
            if proc.stdout.read() or proc.wait():
                raise RuntimeError(f"unexpected output or exit code for {command}")
            return times[0], times[1], rss
        finally:
            signal.alarm(0)
            if proc.poll() is None:
                proc.kill()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True)
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("rounds must be positive")
    signal.signal(signal.SIGALRM, scan.timeout)
    import importlib.metadata
    report = dict(revision=os.environ["RATTLE_REVISION"], host_arch=os.environ["RATTLE_HOST_ARCH"],
                  cpu=min(scan.CPUS), versions={k: importlib.metadata.version(k)
                  for k in ("pandas", "polars", "pyarrow", "numpy")}, rounds=args.rounds)
    scan.arrow()
    for case in KEYS:
        n, expected = reference(case)
        names = ["rattle", "pandas", "polars"]
        results = {name: dict(first_ns=[], samples_ns=[], peak_rss_kib=[]) for name in names}
        for i in range(args.rounds + 1):
            for name in names:
                first, repeat, rss = sample(args.binary, name, case, expected)
                if i:
                    results[name]["first_ns"].append(first)
                    results[name]["samples_ns"].append(repeat)
                    results[name]["peak_rss_kib"].append(rss)
            names = names[1:] + names[:1]
        for data in results.values():
            data["summary_ns"] = scan.summary(data["samples_ns"])
            data["summary_first_ns"] = scan.summary(data["first_ns"])
            data["summary_rss_kib"] = scan.summary(data["peak_rss_kib"])
        report[case] = dict(rows=n, output=expected, engines=results,
                            slower_than_pandas=scan.slower_than_pandas(results))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    if sys.argv[1:2] == ["_peer"]:
        peer(*sys.argv[2:])
    else:
        main()
