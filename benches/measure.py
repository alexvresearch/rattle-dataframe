"""Interleave seven pairs. A failed comparison invalidates the entire run."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import tempfile


def rattle(binary):
    output = subprocess.check_output([binary], text=True, timeout=120).splitlines()
    if not output or not re.fullmatch(r"[1-9][0-9]*", output[0]):
        raise ValueError("Expected elapsed nanoseconds followed by the result")
    return int(output[0]), output[1:]


def pair(binary, order):
    import workload

    workload.setup()
    if order == "peer":
        ref, expected = workload.peer()
        ns, lines = rattle(binary)
    else:
        ns, lines = rattle(binary)
        ref, expected = workload.peer()
    if type(ref) is not int or ref <= 0:
        raise ValueError("Invalid reference time")
    checked = workload.check(lines, expected)
    if order == "preflight":
        # Exercise the failure paths without charging either implementation.
        for bad in ([], lines + ["extra"], ["bad"] + lines[1:]):
            try:
                workload.check(bad, expected)
            except ValueError:
                continue
            raise ValueError("Checker accepted a corrupted result")
        return {"workload": workload.describe(), "check": checked}
    return {"first": order, "rattle_ns": ns, "peer_ns": ref, "check": checked}


def isolated(binary, order):
    # Fresh fixtures and interpreter state, including when the peer runs first.
    command = [sys.executable, "-B", Path(__file__).resolve(), binary, "--pair", order]
    with tempfile.TemporaryDirectory() as folder:
        output = subprocess.check_output(command, cwd=folder, text=True, timeout=300)
    return json.loads(output)


def summarize(samples):
    return {"min": min(samples), "median": statistics.median(samples), "max": max(samples)}


def measure(binary, smoke):
    result = isolated(binary, "preflight")
    if smoke:
        return result
    samples = [isolated(binary, "rattle" if i % 2 == 0 else "peer") for i in range(7)]
    result["samples"] = samples
    result["summary_ns"] = {
        side: summarize([s[side + "_ns"] for s in samples]) for side in ("rattle", "peer")
    }
    result["python"] = platform.python_version()
    result["platform"] = platform.platform()
    result["binary_sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--smoke", action="store_true", help="run only the correctness check")
    parser.add_argument("--pair", choices=["preflight", "rattle", "peer"], help=argparse.SUPPRESS)
    args = parser.parse_args()
    for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
                     "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[variable] = "1"
    binary = args.binary.resolve(strict=True)
    report = pair(binary, args.pair) if args.pair else measure(binary, args.smoke)
    print(json.dumps(report, indent=2, allow_nan=False))
