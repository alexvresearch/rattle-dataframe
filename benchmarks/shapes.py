"""Compare two Rattle builds across grouped and ordinary Utf8 workloads."""
import argparse
import json
import os
from pathlib import Path
import platform
import signal
import statistics
import struct
import sys

import scan  # Pins this process and its children to one Linux CPU.

CASES = {
    "group_few": "Cycle through 28 composite keys.",
    "group_many": "Cycle through rows // 4 composite keys.",
    "group_shuffled": "Same rows as group_many, shuffled with a fixed seed.",
    "group_skewed": "Shuffle four hot keys (80% of rows) and a tail of singletons.",
    "prefix_short": "Trim, lowercase, starts_with('m') on eight repeated ASCII labels.",
    "prefix_unique": "Trim, lowercase, starts_with('m') on unique multilingual strings.",
    "length_short": "Replace a with ae, uppercase, len_chars on eight repeated ASCII labels.",
    "length_unique": "Replace a with ae, uppercase, len_chars on unique multilingual strings.",
}
SHORT = (" Metro ", "West", " MEADOW", "map", "river", " sea ", "Harbor", "Bay ")
CITIES = (" Málaga", "東京", " Straße", "MÜNCHEN", " القاهرة", "Київ", "İstanbul", " Montréal")


def checksum(cells):
    """Ordered 64-bit checksum. Null has a reserved quiet NaN bit pattern."""
    digest = 0
    for value in cells:
        word = 0x7ff8000000000001 if value is None else value
        digest = ((digest ^ word) * 1099511628211) & 0xffffffffffffffff
    return digest


def group_oracle(case, rows):
    order = range(rows)
    if case in ("group_shuffled", "group_skewed"):
        order = list(order)
        state = 42
        for end in range(rows - 1, 0, -1):
            state = (state * 1664525 + 1013904223) % (1 << 32)
            swap = state * (end + 1) // (1 << 32)
            order[end], order[swap] = order[swap], order[end]

    groups = {}
    for i in order:
        if case == "group_skewed":
            slot = i % 5 if i % 5 < 4 else 4 + i // 5
        else:
            slot = i % (28 if case == "group_few" else max(1, rows // 4))
        site, kind = divmod(slot, 7)
        key = site if i % 41 else None, kind if i % 67 else None
        state = groups.setdefault(key, [0, 0])
        if i % 13:
            state[0] += i * 17 % 1009 - 504
            state[1] += 1

    def cells():
        for key, (total, count) in groups.items():
            yield from key  # Insertion order is part of GroupReport's contract.
            yield total if count else None
            yield count
            yield struct.unpack("<Q", struct.pack("<d", total / count))[0] if count else None

    return len(groups), checksum(cells())


def text_cells(case, rows):
    for i in range(rows):
        if i % 13 == 0:
            yield None
            continue
        if case.endswith("_short"):
            text = SHORT[i % len(SHORT)]
        else:
            text = f"{CITIES[i % len(CITIES)]}-{i}-{'界' * (i % 17)} "
        if case.startswith("prefix_"):
            yield text.strip().lower().startswith("m")
        else:
            yield len(text.replace("a", "ae").upper())


def measure(args, case):
    if case.startswith("group_"):
        expected = group_oracle(case, args.rows)
    else:
        expected = args.rows, checksum(text_cells(case, args.rows))
    builds = (("before", args.baseline), ("after", args.binary))
    records = {key: dict(samples_ns=[], first_ns=[], peak_rss_kib=[]) for key, _ in builds}
    for turn in range(-scan.WARMUPS, args.rounds):
        for name, path in (reversed(builds) if turn % 2 else builds):
            cmd = [path, case, str(args.rows), str(args.batch)]
            count, digest, nbytes, ns, first, rss = scan.child(cmd, None, None)
            if (count, digest) != expected or nbytes != 0:
                raise ValueError(f"{case} {name} got {(count, digest, nbytes)}, expected {(*expected, 0)}")
            if min(ns, first, rss) <= 0:
                raise ValueError(f"{case} {name} invalid sample: {ns}, {first}, {rss}")
            if turn >= 0:
                record = records[name]
                record["samples_ns"].append(ns)
                record["first_ns"].append(first)
                record["peak_rss_kib"].append(rss)
    for record in records.values():
        record["summary_ns"] = scan.summary(record["samples_ns"])
        record["summary_first_ns"] = scan.summary(record["first_ns"])
        record["summary_rss_kib"] = scan.summary(record["peak_rss_kib"])
    ratios = [before / after for before, after in zip(records["before"]["samples_ns"],
                                                     records["after"]["samples_ns"])]
    speedup = statistics.median(ratios)
    before, after = (record["summary_ns"]["median"] / 1e6 for record in records.values())
    print(f"{case:16} {before:.3f} -> {after:.3f} ms, paired median {speedup:.3f}x", file=sys.stderr)
    return dict(fixture=CASES[case], rows_out=expected[0], checksum=f"{expected[1]:016x}",
                paired_median_speedup=speedup, **records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=Path("/query"))
    parser.add_argument("--baseline", type=Path, default=Path("/before"))
    parser.add_argument("--rows", type=int, default=200_000)
    parser.add_argument("--batch", type=int, default=16_384)
    parser.add_argument("--rounds", type=int, default=8)
    args = parser.parse_args()
    if min(args.rows, args.batch, args.rounds) < 1:
        parser.error("rows, batch and rounds must be positive")
    args.binary = args.binary.resolve(strict=True)
    args.baseline = args.baseline.resolve(strict=True)
    signal.signal(signal.SIGALRM, scan.timeout)
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo")
                .read_text().splitlines() if line.startswith("model name")), "unknown")
    report = dict(
        revision=os.getenv("RATTLE_REVISION") or os.getenv("GITHUB_SHA"),
        baseline_revision=os.getenv("RATTLE_BASELINE"), host_arch=os.getenv("RATTLE_HOST_ARCH"),
        run_id=os.getenv("GITHUB_RUN_ID"), cpu=cpu, system=platform.system(), arch=platform.machine(),
        kernel=platform.release(), python=platform.python_version(), load_before=os.getloadavg(),
        available_cpus=len(scan.CPUS), pinned_cpu=min(scan.CPUS), threads=1,
        binary_sha256=scan.digest(args.binary), baseline_sha256=scan.digest(args.baseline),
        driver_sha256=scan.digest(__file__), scan_sha256=scan.digest(scan.SCRIPT),
        rows=args.rows, batch=args.batch, rounds=args.rounds, warmups=scan.WARMUPS,
        timing="Alternate before/after order each round. Fresh process per build and round. "
               "First call then repeat on the same inputs. Time GroupReport construction through finish "
               "or RecordBatch.eval only. Speedup is median of paired repeat times before/after.",
        rss="Child VmHWM in KiB through first result including startup, input and checksum.",
        inputs="Group by two Int64 columns in batches, sum/count/mean of signed Int64 scores. "
               "Site and kind null at multiples of 41 and 67, so key counts are before masking. "
               "Text uses one ordinary Utf8 column. Score and label null at multiples of 13.",
        validation="Compare both calls with Python's ordered checksum over all output cells "
                   "including null markers and exact Float64 mean bits.",
    )
    report["cases"] = {case: measure(args, case) for case in CASES}
    report["validated_queries"] = len(CASES) * 4 * (args.rounds + scan.WARMUPS)
    report["load_after"] = os.getloadavg()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
