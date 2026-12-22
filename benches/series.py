"""Compare named joins, aligned file reads and time windows on one Linux CPU."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import signal
import sys
import tempfile
from contextlib import chdir

import scan  # Pin CPU and thread pools before loading data libraries.
import aligned
import joins
import timed
import probe
import matchtime
import packed

SCRIPT = Path(__file__).resolve()
ENGINES = ("rattle", "pandas", "polars")
MODULES = (joins, aligned, timed, probe, matchtime, packed)
ADAPTERS = {name: module for module in MODULES for name in module.MODES}
PREFIX = {"rattle": "", "rattle_table": "", "rattle_owned": "owned_", "rattle_view": "view_",
          "rattle_reuse": "reuse_",
          "rattle_expanded": "expanded_", "rattle_visit": "visit_"}


def run_peer(mode, engine, rows, batch):
    if engine == "pandas":
        scan.arrow()
    else:
        import polars as pl
        if pl.thread_pool_size() != 1:
            raise RuntimeError("expected one Polars worker")
    for turn in range(2):
        if turn and sys.stdin.readline() != "again\n":
            raise RuntimeError("missing repeat signal")
        count, check, details, ns = ADAPTERS[mode].peer(engine, mode, rows, batch)
        file_query = ADAPTERS[mode] in (aligned, probe) or mode in packed.FILE_MODES
        print(count, check, -1 if file_query else 0, ns)
        print(*(item for pair in enumerate(details) for item in pair), flush=True)


def sample(args, cwd, mode, engine, expected, nbytes):
    count, check, details = expected
    if engine in PREFIX:
        command = PREFIX[engine] + mode
        block = args.rows if engine == "rattle_table" else args.batch
        cmd = [args.binary, command, str(args.rows), str(block)]
    else:
        cmd = [sys.executable, "-B", SCRIPT, "_peer", mode, engine, str(args.rows), str(args.batch)]
    # The shared gate checks all (index, checksum) pairs on both calls.
    actual = scan.child(cmd, cwd, list(enumerate(details)))
    if actual[:3] != (count, check, nbytes):
        raise ValueError(f"{mode} {engine}: got {actual[:3]}, expected {(count, check, nbytes)}")
    if min(actual[3:]) <= 0:
        raise ValueError(f"{mode} {engine}: nonpositive time or RSS")
    return actual[3:]


def measure(args, cwd, mode, info):
    expected = ADAPTERS[mode].reference(mode, args.rows, args.batch)
    result = {}
    engines = ENGINES
    if ADAPTERS[mode] is joins:
        engines = (*engines, "rattle_owned")
    if mode == "joins_dense":
        engines = (*engines, "rattle_view")
    if ADAPTERS[mode] is timed:
        engines = (*engines, "rattle_table")
    if mode in packed.FILE_MODES:
        engines = (*engines, "rattle_expanded", "rattle_visit")
    elif mode in ("packed_access", "packed_expr"):
        engines = (*engines, "rattle_expanded")
    if mode in ("packed_ipc", "packed_convert"):
        engines = (*engines, "rattle_reuse")
    for engine in engines:
        nbytes = None if info.get("bytes_read") == -1 else 0
        result[engine] = dict(count=expected[0], checksum=expected[1], checks=expected[2],
                              bytes_read=nbytes, samples_ns=[], first_ns=[], peak_rss_kib=[])
    for turn in range(-scan.WARMUPS, args.rounds):
        start = turn % len(engines)
        for engine in engines[start:] + engines[:start]:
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
    medians = {k: v["summary_ns"]["median"] for k, v in result.items()}
    relative = {peer: medians["rattle"] / medians[peer] for peer in ENGINES[1:]}
    return dict(**info, engines=result, rattle_time_over_peer=relative,
                slower_than=[k for k, ratio in relative.items() if ratio > 1],
                slower_than_pandas=scan.slower_than_pandas(result),
                validated_queries=2 * len(engines) * (args.rounds + scan.WARMUPS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=Path("/query"))
    parser.add_argument("--rows", type=int, default=500_000)
    parser.add_argument("--batch", type=int, default=16_384)
    parser.add_argument("--rounds", type=int, default=8)
    parser.add_argument("--cases", nargs="+", choices=ADAPTERS, default=list(ADAPTERS))
    args = parser.parse_args()
    if len(set(args.cases)) != len(args.cases):
        parser.error("duplicate case")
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
        adapters_sha256={m.__name__: scan.digest(Path(m.__file__)) for m in MODULES},
        validation="Check count, checksum and ordered details against an independent oracle on both calls.",
    )
    for package in ("numpy", "pandas", "polars", "pyarrow"):
        report[package] = importlib.metadata.version(package)
    for mode in args.cases:
        with tempfile.TemporaryDirectory() as cwd, chdir(cwd):
            info = ADAPTERS[mode].fixture(mode, args.rows, args.batch)
            report[mode] = measure(args, cwd, mode, info)
    report["load_after"] = os.getloadavg()
    report["validated_queries"] = sum(report[k]["validated_queries"] for k in args.cases)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if sys.argv[1:2] == ["_peer"]:
        run_peer(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
    else:
        main()
