# Rattle, pandas and Polars benchmarks

On one million rows, Rattle's lazy filter and projection took **4.358 ms**, down from **5.092 ms** with the eager API. Rattle finished ahead of pandas for that query and the floating-point summary. Both pandas and Polars finished ahead of Rattle on the grouped sums. Polars had the lowest median on all four million-row queries.

[Raw timings](results.json) · [GitHub Actions run](https://github.com/alexvresearch/rattle-dataframe/actions/runs/50870820233) · [Measured revision](https://github.com/alexvresearch/rattle-dataframe/tree/ebeb4535387a47d4d2113709b191259d002ad823) · [Reproduce](#reproduce)

## Results

Each entry shows **median milliseconds (minimum–maximum)** over 12 runs on one logical CPU. Lower is faster. The table includes all 312 timed queries. All 6,919 calls including warmups and separate probes passed the reference checks.

| Rows | Query | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 1,000,000 | Filter and project | 4.358 (4.293–4.622) | 5.692 (5.386–6.342) | 2.211 (2.088–2.605) |
| 1,000,000 | Floating-point summary | 1.789 (1.767–2.236) | 4.186 (4.167–4.301) | 1.309 (1.282–1.529) |
| 1,000,000 | Group sum | 17.856 (17.615–18.215) | 9.686 (8.822–10.331) | 6.739 (6.416–7.730) |
| 1,000,000 | CSV to group sum | 91.475 (89.640–92.292) | 48.012 (46.324–49.809) | 35.068 (33.375–37.535) |
| 100,000 | Filter and project | 0.431 (0.422–0.450) | 0.745 (0.691–0.897) | 0.467 (0.430–0.541) |
| 100,000 | Floating-point summary | 0.177 (0.175–0.191) | 0.362 (0.327–0.422) | 0.174 (0.143–0.233) |
| 100,000 | Group sum | 1.779 (1.753–1.798) | 1.287 (1.227–1.338) | 1.078 (1.045–1.136) |
| 100,000 | CSV to group sum | 8.272 (8.092–8.720) | 7.443 (7.332–7.863) | 3.902 (3.852–4.165) |

Rattle uses the lazy pipeline for filter and project. The eager version took 5.092 (4.881–5.354) ms on one million rows and 0.465 (0.451–0.512) ms on 100,000 rows.

At 100,000 rows the Rattle and Polars ranges overlap for filter and project and for the floating-point summary. Those two comparisons are inconclusive.

## Where the time goes

The million-row Rattle group sum took about 20% of the time of the full CSV query. Starting from CSV added about 74 ms to the median. That difference includes string allocation, integer conversion and cleanup. It does not isolate the parser. In a separate probe, Rattle used 0.27 CPU seconds over 0.273 seconds of wall time for three CSV queries, close to one full core.

The [first run](https://github.com/alexvresearch/rattle-dataframe/actions/runs/50870067401) covered the first three workloads in the query list below. It measured 4.280 ms for the million-row lazy filter, 17.381 ms for group sum and 90.285 ms for CSV to group sum. The table reports only the expanded run.

## Environment

The December 21, 2026 run used a GitHub-hosted Ubuntu 24.04 x86-64 VM with four logical CPUs on an Intel Xeon 6975P-C. The one-minute load average was 2.66 before the run and 2.48 afterward. The [runner](../run) pins the Rattle compiler image. Python 3.12.16 ran NumPy 2.5.5, pandas 3.1.2 and Polars 2.2.0.

These numbers describe warm, single-CPU execution on a narrow synthetic table. They do not measure parallel throughput, cold starts, file I/O, or workloads with strings and missing values.

## Reproduce

Use Linux x86-64 with AVX2, Docker and Python 3.12. From the repository root, run the following commands. The compiler runs in Docker and writes an optimized Linux executable to `.work/bench/query`. Run the driver on the same Linux host.

```sh
./run build-benchmark
python3.12 -m venv .work/bench/venv
. .work/bench/venv/bin/activate
python -m pip install --only-binary=:all: -r benchmarks/requirements.txt
python benchmarks/compare.py > .work/bench/results.json
```

For a quick check use `--sizes 10000 --rounds 2`. The [manual workflow](../.github/workflows/benchmark.yml) runs the default sizes and uploads `results.json`.

## Queries

The [driver](compare.py) generates a CSV with two signed 64-bit columns using NumPy's `default_rng(12345)`. It samples keys uniformly from 0 through 1,023 and values from −1,000 through 1,000, inclusive. The rows have no missing fields. Every engine reads the same bytes.

1. **Filter and project** keeps rows where `value > 0` and materializes `3 * value + key` in input order. Rattle tests both eager and lazy execution. The eager filter copies matching rows. The lazy pipeline computes the output directly. Polars uses a lazy expression and calls `collect()`. pandas uses a boolean mask and Series arithmetic.
2. **Group sum** totals `value` by `key` on a preloaded table and returns both columns in ascending key order. Rattle uses checked `i64` addition in a `BTreeMap`. pandas sorts the groups. Polars sorts after aggregation. The data fits in `i64` for all three.
3. **CSV to group sum** starts with the CSV in memory and includes parsing, conversion and the same grouped calculation. Rattle parses a UTF-8 string into owned fields and converts them to integers. pandas and Polars read bytes with explicit integer types. Disk reads are outside the timer.
4. **Floating-point summary** computes count, sum, minimum, maximum and mean on a prebuilt `f64` column. Dividing the integer values by 16 gives exact binary fractions. Rattle uses a compensated sum and checks for non-finite inputs and overflow. pandas uses five Series reductions. Polars selects five aggregate expressions. The inputs avoid rounding differences in the sum, so every result can be compared exactly.

## Measurement

- The [Rattle program](query.rt) runs in a persistent process compiled with `-O3 --unproved`. Its timer uses `Instant`. Python uses `perf_counter_ns`. All queries finish materializing results before the timer stops. Compilation, imports, process startup, data generation, communication and conversion for comparison are excluded.
- Each engine runs twice to warm up and 12 times for measurement. The starting engine rotates each round. Every engine runs first equally often within a query. The driver pins itself and its child to the same logical CPU and sets Polars and numerical library worker counts to one.
- A separate Python implementation reads the CSV with the standard library and uses Python integers. The driver checks the full output against that reference after every call, including row order, shape and numeric type after conversion. A mismatch or failed command aborts the run.
- The JSON includes separate CPU probes from Linux `/proc`. Probe wall time includes transport and validation. CPU time is for the measured process, so the Rattle probe excludes work in the Python driver. Probe durations do not enter the medians.
