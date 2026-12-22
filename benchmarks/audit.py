"""List every slower Rattle median alongside pandas in the recorded benchmarks."""
import argparse
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def cases(report, metric):
    for dataset in report.get("datasets", ()) if metric == "samples_ns" else ():
        for name, case in dataset["queries"].items():
            yield name, dataset["rows"], case["samples_ns"]
    for name, case in list(report.items()) + list(report.get("formats", {}).items()):
        if not isinstance(case, dict) or "engines" not in case:
            continue
        engines = case["engines"]
        if "pandas" not in engines:
            continue
        times = {}
        for key, engine in engines.items():
            if metric not in engine:
                continue
            samples = engine[metric]
            field = {"samples_ns": "summary_ns", "first_ns": "summary_first_ns",
                     "peak_rss_kib": "summary_rss_kib"}[metric]
            if field in engine:
                summary = engine[field]
                if (min(samples), median(samples), max(samples)) != (
                        summary["minimum"], summary["median"], summary["maximum"]):
                    raise ValueError(f"{name} {key} summary mismatch")
            times[key] = samples
        if not times:
            continue
        if metric == "samples_ns" and "slower_than_pandas" in case:
            actual = {k for k, t in times.items() if slower(k, t, times["pandas"])}
            if actual != set(case["slower_than_pandas"]):
                raise ValueError(f"{name} inconsistent pandas comparison")
        yield name, case["rows"] if "rows" in case else report["rows"], times


def slower(key, times, pandas):
    # A first-block read returns fewer rows than the reference.
    return (key == "rattle" or key.startswith("rattle_")) and key != "rattle_first" and (
        median(times) > median(pandas))


def losses(paths, metric):
    scale = 1024 if metric == "peak_rss_kib" else 1e6
    for path in paths:
        report = json.loads(path.read_text())
        for name, rows, engines in cases(report, metric):
            if "pandas" not in engines:
                continue
            ref = engines["pandas"]
            for key, samples in engines.items():
                if slower(key, samples, ref):
                    overlap = max(samples) >= min(ref) and max(ref) >= min(samples)
                    yield (path.name, rows, name, key, median(samples) / scale,
                           median(ref) / scale, "yes" if overlap else "no")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="*", default=sorted(ROOT.glob("*.json")))
    metrics = {"repeat": ("samples_ns", "repeat time", "milliseconds"),
               "first": ("first_ns", "first-call time", "milliseconds"),
               "rss": ("peak_rss_kib", "peak process memory", "MiB")}
    parser.add_argument("--metric", choices=metrics, default="repeat")
    args = parser.parse_args()
    metric, name, unit = metrics[args.metric]
    rows = list(losses(args.files, metric))
    print(f"# Higher {name} than pandas\n")
    print("[Benchmarks](README.md) · [Latest comparisons and analysis](indices.md)\n")
    print(f"Each row compares the two {name} medians in one saved run, in {unit}.")
    print("A higher Rattle median appears even if the sample ranges overlap.")
    print("The last column compares those ranges. It is not a significance test.\n")
    print("Runs cover different revisions. They include historical baselines, full-read")
    print("controls, and earlier implementations such as `rattle_old`. First-block")
    print("reads are excluded because they return fewer rows. Files link to the")
    print("complete measurements. Runs without the selected metric are omitted.")
    print(f"Run `python3 benchmarks/audit.py --metric {args.metric}` to regenerate.\n")
    print("| Run | Rows | Query | Path | Rattle | pandas | Overlap |")
    print("| --- | ---: | --- | --- | ---: | ---: | --- |")
    for file, count, case, key, value, ref, overlap in rows:
        print(f"| [{file}]({file}) | {count:,} | `{case}` | `{key}` | {value:.3f} | {ref:.3f} | {overlap} |")


if __name__ == "__main__":
    main()
