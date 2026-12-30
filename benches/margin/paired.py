import hashlib
import json
import os
import re
import statistics
import subprocess
from pathlib import Path

MODES = ("direct", "named", "reuse")
PATTERN = re.compile(r"(direct|named|reuse) (cap|all) 1000000 rows (\d+) ns before VmHWM:\s+(\d+) kB after VmHWM:\s+(\d+) kB")


def reference(budget):
    # Scalar oracle. Dict insertion order is the order of first retained keys.
    groups = {}
    retained = 0
    for i in range(1_000_000):
        if i % 31 == 0:
            key = -1
        elif i % 43 == 0:
            continue
        else:
            key = i * 37 % 101 - i * 7 % 83
            if key <= 0:
                continue
        groups[key] = groups.get(key, 0) + 1
        retained += 1
        if budget == "cap" and retained == 200_003:
            assert 250_000 <= i < 500_000
            break
    assert groups[-1] > 0 and len(groups) > 1
    return [[k, k * n if k > 0 else -1, n if k > 0 else 0, n] for k, n in groups.items()]


def measure(mode, budget, expected):
    lines = subprocess.check_output(["./run-margin", mode, budget], timeout=120, text=True).splitlines()
    m = PATTERN.fullmatch(lines[0])
    assert m and (mode, budget) == m.groups()[:2], lines[0]
    ns, before, after = map(int, m.groups()[2:])
    assert ns > 0 and after >= before > 0
    actual = [list(map(int, line.split())) for line in lines[1:]]
    assert actual == expected, (mode, budget, actual, expected)
    return dict(ns=ns, start_kib=before, peak_kib=after, growth_kib=after-before, raw=lines[0])


def paired(budget):
    expected = reference(budget)
    rounds = []
    for i in range(10):
        shift = (i // 2) % 3
        order = MODES[shift:] + MODES[:shift]
        if i % 2:
            order = order[::-1]
        results = {mode: measure(mode, budget, expected) for mode in order}
        rounds.append(dict(order=order, results=results))
    metrics = ("ns", "start_kib", "peak_kib", "growth_kib")
    medians = {mode: {k: statistics.median(r["results"][mode][k] for r in rounds)
                      for k in metrics} for mode in MODES}
    savings = {}
    for a, b in (("direct", "reuse"), ("direct", "named"), ("named", "reuse")):
        savings[a + "_minus_" + b] = {
            k: statistics.median(r["results"][a][k] - r["results"][b][k] for r in rounds)
            for k in metrics}
    return dict(retained=sum(row[3] for row in expected), ordered_output=expected,
                rounds=rounds, medians=medians, paired_median_differences=savings)


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {0}
    out = dict(host=os.environ["HOST"], affinity=sorted(os.sched_getaffinity(0)),
               sha256={f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
                       for f in ["run-margin", "margin.rt", "paired.py"]},
               budgets={b: paired(b) for b in ("all", "cap")})
    print(json.dumps(out, indent=2))
