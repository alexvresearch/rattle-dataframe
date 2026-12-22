# Two public datasets in Rattle, pandas and Polars

[Reports and inputs](../examples/fieldwork/) · [Native Zstandard measurements](fieldwork-native.json) · [Historical Snappy measurements](fieldwork.json) · [Comparison driver](fieldwork.py) · [Benchmark index](README.md)

The [penguin report](../examples/fieldwork/penguins.rt) reads 344 CSV
records and groups them by species and island. Five groups contain
342 measured weights and two missing values. The [taxi report](../examples/fieldwork/trips.rt)
projects three columns from two 20-column Parquet files, keeps 104,412
of 110,128 trips and joins a CSV directory on pickup location. The
seven borough groups include separate `Unknown` and `N/A` labels.

## Native Zstandard timings

Measured at [da7c21b](https://github.com/alexvresearch/rattle-dataframe/tree/da7c21b4a4f8731077d71bb5fa69a173e8f3e765)
from the [raw native results](fieldwork-native.json). All three engines
read the pinned CSV and original Zstandard Parquet files directly
without Snappy transcoding. Times are milliseconds and peak memory is
median Linux `VmHWM` in MiB through the first checked result. Lower is
faster. Repeat ranges show the minimum and maximum across five rounds.

| Report | Engine | Repeat median (ms) | Repeat range (ms) | First median (ms) | Peak (MiB) |
| --- | --- | ---: | ---: | ---: | ---: |
| Penguins | Rattle | 0.310 | 0.243–0.597 | 5.540 | 19.062 |
| Penguins | pandas | 6.995 | 5.983–8.262 | 88.964 | 150.629 |
| Penguins | Polars | 3.191 | 2.958–3.770 | 130.174 | 135.316 |
| Taxi trips | Rattle | 8.698 | 8.646–9.311 | 33.359 | 25.164 |
| Taxi trips | pandas | 21.433 | 20.013–23.028 | 258.298 | 201.336 |
| Taxi trips | Polars | 9.440 | 9.335–10.112 | 221.759 | 156.848 |

After a warmup, the [driver](fieldwork.py) rotated engine order across
five rounds, starting a fresh process for each engine and report. It checked
both calls against an independent row-by-row calculation. Labels and
counts must match exactly. Floating-point results have relative and
absolute tolerances of `1e-12`.

The taxi report took 8.698 ms on repeat in Rattle and 9.440 ms in Polars.
The two ranges were only 0.024 ms apart at their closest. These results
cover one logical CPU in Linux x86-64 Docker under Rosetta on an Apple
M4 Pro with pandas 3.1.2, Polars 2.2.0, PyArrow 27.0.0 and NumPy 2.5.5.
They measure complete reports, including filtering, joins and grouping.
They do not isolate codec speed or predict multicore performance.

## Historical timings with Snappy

These figures use the converted taxi files at [9c3c512](https://github.com/alexvresearch/rattle-dataframe/tree/9c3c5124165dbdb99fcd1b7c5790ff7f9f3fad40).
The current example reads the two original Zstandard files directly.

Each cell shows median milliseconds with the observed range in parentheses.
Lower is faster. A first call runs after process startup and imports.
A repeat runs the same query in the same process after its first result
has been checked and released. Both calls reopen the input files.

| Report | Call | Rattle | pandas | Polars |
| --- | --- | ---: | ---: | ---: |
| Penguins | First | 5.142 (4.992–6.056) | 80.726 (78.129–91.194) | 121.489 (120.535–125.968) |
| Penguins | Repeat | 0.249 (0.207–0.311) | 5.621 (5.164–6.793) | 2.607 (2.360–3.234) |
| Taxi trips | First | 30.092 (28.316–39.807) | 230.542 (223.788–269.188) | 215.542 (209.155–236.871) |
| Taxi trips | Repeat | 8.162 (7.570–9.528) | 19.105 (18.344–25.491) | 12.329 (8.837–16.420) |

The Rattle median was lower in each of these four comparisons.
The taxi repeat ranges for Rattle and Polars overlap. Timing differences
on these files do not predict rankings on larger inputs, multiple CPUs
or native hardware.

### Peak process memory with Snappy

The table reports median Linux `VmHWM` in MiB through the first
serialized result. This includes the runtime, imports and allocations
during output. It cannot isolate the size of the result or the memory
used by the library alone.

| Report | Rattle | pandas | Polars |
| --- | ---: | ---: | ---: |
| Penguins | 259.2 | 150.6 | 135.0 |
| Taxi trips | 264.1 | 197.7 | 157.0 |

The older runner reserved 256 MiB for generic type tables. See the
[paired memory measurements](memory.md) for the effect of changing
that setting while keeping the files and program fixed.

### Method for the historical comparison

- The [tested revision](https://github.com/alexvresearch/rattle-dataframe/tree/9c3c5124165dbdb99fcd1b7c5790ff7f9f3fad40)
  ran on one logical CPU in Linux x86-64 Docker under Rosetta on an
  Apple M4 Pro. Thread pools were limited to one worker each. The
  Rattle examples were compiled together at `-O3`. Versions were
  pandas 3.1.2, Polars 2.2.0, PyArrow 27.0.0 and NumPy 2.5.5.
- One discarded round warmed the file cache, then six measured rounds
  rotated engine order. Every engine started a fresh process per round
  and workload. Timers include opening, decoding, filtering, lookup
  validation, joining and aggregating where applicable. Output conversion
  to JSON, process startup, downloads and format preparation are excluded.
- The [source files](../examples/fieldwork/SHA256SUMS) have pinned hashes.
  PyArrow transcodes the original Zstandard taxi files to Snappy and
  checks equality of all columns. Every engine reads those same copies.
  This does not measure native Zstandard support.
- Rattle uses a declared taxi schema and a categorical lookup column.
  pandas concatenates projected monthly tables before filtering.
  Polars runs lazy scans. The reports have equivalent outputs and
  different execution plans.
- A separate row-by-row calculation reads the original CSV and Zstandard
  files. Every first and repeat result, including warmup, must match the
  reference by key. Counts and labels must agree exactly. Floating-point
  results use relative and absolute tolerances of `1e-12`.
- The taxi data includes extreme recorded distances. For example, one Bronx
  pickup has 154,650.47 miles. All three engines keep these records.
  The mean here tests computation on raw observations.

## Reproduce

Download and verify the pinned inputs once, then redirect results
outside `benchmarks/` so the driver can record the current commit.

For the native Zstandard measurements at
[da7c21b](https://github.com/alexvresearch/rattle-dataframe/tree/da7c21b4a4f8731077d71bb5fa69a173e8f3e765):

```sh
sh examples/fieldwork/prepare.sh
./run benchmark --fieldwork --rounds 5 > .work/fieldwork-native.json
```

For the historical Snappy reproduction at
[9c3c512](https://github.com/alexvresearch/rattle-dataframe/tree/9c3c5124165dbdb99fcd1b7c5790ff7f9f3fad40),
use a checkout of that revision.

```sh
sh examples/fieldwork/prepare.sh
./run benchmark --fieldwork --rounds 6 > .work/fieldwork-results.json
```

See the [filter measurements](retention.md) for a separate comparison
of two implementations on controlled masks.
