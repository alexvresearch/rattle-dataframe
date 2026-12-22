# Memory reuse during filtering

[Scan guide](../docs/scans.md) · [Program](retention.rt) · [Raw timings](retention.csv) · [Benchmark index](README.md)

A lazy scan takes ownership of each input batch. When a filter keeps
all rows, the scan can return the batch immediately. For a dense
selection it can move surviving values within the original buffers
instead of cloning strings and binary payloads. If fewer than half the
rows survive, allocating smaller buffers avoids retaining the entire
input capacity.

## Time to filter 100,000 rows

Each entry is a median in milliseconds with the observed range in
parentheses. The numeric table has an integer ID, an integer bucket
and a floating-point value. The second table adds a UTF-8 city name.

| Table | Kept | Before | After | Change |
| --- | ---: | ---: | ---: | ---: |
| Numeric | 5% | 0.474 (0.426–0.877) | 0.448 (0.440–0.622) | -5% |
| Numeric | 50% | 0.521 (0.506–0.599) | 0.447 (0.416–0.543) | -14% |
| Numeric | 95% | 0.534 (0.514–0.726) | 0.457 (0.445–0.496) | -14% |
| Numeric | 100% | 0.499 (0.484–1.944) | 0.183 (0.179–0.190) | -63% |
| Numeric + text | 5% | 0.945 (0.859–1.978) | 0.875 (0.840–1.015) | -7% |
| Numeric + text | 50% | 1.310 (1.244–1.458) | 0.750 (0.746–0.777) | -43% |
| Numeric + text | 95% | 1.706 (1.659–2.334) | 0.663 (0.657–0.708) | -61% |
| Numeric + text | 100% | 2.153 (1.982–2.405) | 0.183 (0.180–0.237) | -92% |

The largest difference was the all-pass string table, where the scan
can skip all output copies. The 5% cases use the copying algorithm on
both revisions. Their small differences do not establish a benefit for
sparse masks. The [mask tests](../tests/scan_filter.rt) verify dense
buffer reuse by address and compare values against the borrowed filter.
This experiment measures elapsed time. It does not measure process RSS.

## Reproduce

```sh
sh benchmarks/retention.sh > .work/filter-times.csv
```

Use a Git clone with [the baseline](https://github.com/alexvresearch/rattle-dataframe/tree/08cfaa84f01660dbe47a51977a32f3ab42660333)
in its history. The script compiles the same program at `-O3` against
the baseline and the [updated source](https://github.com/alexvresearch/rattle-dataframe/tree/9c3c5124165dbdb99fcd1b7c5790ff7f9f3fad40).
It runs the original, updated, updated and original builds in that order.
Each process executes all eight cases eight times. Discard pass zero
from each process and take the median of the remaining 14 samples per
cell. The runner pins one logical CPU on Linux x86-64 in Docker under
Rosetta on an Apple M4 Pro.

The predicate compares `(row × 37) mod 100` with the threshold, so the
input order and exact number of matches are reproducible. The timer
includes evaluation, result construction and release of unkept data.
Input construction, query definition and validation are outside the
timer. Every pass checks the result length, IDs, numeric values and
city labels in input order.
