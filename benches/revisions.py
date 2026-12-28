"""Replay the same workload on two Rattle binaries and the original peer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

from measure import rattle, summarize


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trial(task, programs, order):
    task.setup()
    results, elapsed = {}, {}
    for name in order:
        if name == "peer":
            elapsed[name], expected = task.peer()
        else:
            elapsed[name], results[name] = rattle(programs[name])
        if type(elapsed[name]) is not int or elapsed[name] <= 0:
            raise ValueError(f"Bad elapsed time from {name}")
    lines = results["before"]
    if any(output != lines for output in results.values()):
        raise ValueError("Outputs changed between revisions")
    check = task.check(lines, expected)
    return {"order": order, "elapsed_ns": elapsed, "check": check,
            "output_sha256": hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest()}


def compare(task, programs, arguments):
    def isolated(order):
        cmd = [sys.executable, "-B", Path(__file__).resolve(), *arguments, "--order", *order]
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.check_output(cmd, cwd=folder, text=True, timeout=300)
        return json.loads(result)

    sides = [*programs, "peer"]
    first = isolated(sides)
    samples = []
    for i in range(7):
        # Rotate the starting point and alternate the direction in complete cycles.
        cycle, offset = divmod(i, len(sides))
        order = sides[offset:] + sides[:offset]
        sample = isolated(order[::-1] if cycle % 2 else order)
        if sample["output_sha256"] != first["output_sha256"]:
            raise ValueError("Unstable output")
        samples.append(sample)
    return {"workload": task.describe(), "check": first["check"],
            "samples": samples,
            "summary_ns": {name: summarize([s["elapsed_ns"][name] for s in samples])
                           for name in sides},
            "python": platform.python_version(), "platform": platform.platform(),
            "binary_sha256": {name: digest(path) for name, path in programs.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--order", nargs="+", help=argparse.SUPPRESS)
    args = parser.parse_args()
    for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
                     "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[variable] = "1"
    import workload as task
    programs = {"before": args.before.resolve(strict=True), "after": args.after.resolve(strict=True)}
    arguments = list(programs.values())
    report = trial(task, programs, args.order) if args.order else compare(task, programs, arguments)
    print(json.dumps(report, indent=2, allow_nan=False))
