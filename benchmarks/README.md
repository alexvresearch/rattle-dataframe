# Rattle, pandas and Polars benchmarks

On one million rows, Rattle and pandas both took **3.100 ms** to filter and project, rounded to three decimals. Rattle took less time than pandas to compute five floating-point statistics. Grouping and CSV processing took longer in Rattle than in either Python library. Polars recorded the lowest median for all four queries at this size.

[Local samples](local.json) · [Measured revision](https://github.com/alexvresearch/rattle-dataframe/tree/8472ccd922bc540027997c04d78ccd61c2ccc0d7) · [Reproduce locally](#reproduce-locally)

## Local results

The table shows **median milliseconds (minimum–maximum)** over 12 runs on one logical CPU of an Apple M4 Pro with x86-64 translation. Lower is faster. All 312 timed queries passed the reference checks, as did all warmups and CPU probes, for 7,248 checked calls in total.

| Rows | Query | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 1,000,000 | Filter and project | 3.100 (2.981–3.178) | 3.100 (2.984–3.421) | 1.922 (1.781–2.147) |
| 1,000,000 | Floating-point summary | 2.795 (2.693–2.965) | 4.875 (4.600–5.483) | 0.976 (0.801–1.232) |
| 1,000,000 | Group sum | 17.161 (16.851–17.819) | 8.844 (8.628–10.156) | 5.582 (5.208–5.957) |
| 1,000,000 | CSV to group sum | 75.331 (74.430–77.745) | 39.834 (39.412–42.490) | 29.838 (29.361–33.514) |
| 100,000 | Filter and project | 0.287 (0.265–0.339) | 0.519 (0.482–0.624) | 0.325 (0.276–0.641) |
| 100,000 | Floating-point summary | 0.275 (0.267–0.282) | 0.547 (0.536–0.580) | 0.118 (0.112–0.134) |
| 100,000 | Group sum | 1.755 (1.653–1.875) | 1.542 (1.146–1.884) | 1.235 (0.866–1.506) |
| 100,000 | CSV to group sum | 7.671 (7.402–7.899) | 6.245 (5.734–7.491) | 4.519 (4.085–4.961) |

Rattle uses the lazy pipeline for filter and project. The eager version took 3.347 (3.177–3.454) ms on one million rows and 0.304 (0.277–0.354) ms on 100,000 rows.

The eager and lazy timing ranges overlap at both sizes. The lazy pipeline avoids a copy of every matching row, but the size of any timing improvement is uncertain.

## Where the time goes

Rattle took 17.161 ms to group a million typed rows, about 23% of the 75.331 ms for the full CSV query. Starting with CSV added about 58 ms to the median. That difference includes string allocation, integer conversion and cleanup. It does not isolate the parser. In a separate probe, Rattle used 0.30 CPU seconds over 0.305 seconds of wall time for four CSV queries, close to one full core.

## Environment

The December 21, 2026 run used local Docker on an Apple M4 Pro. Colima provided an eight-CPU Linux VM with Rosetta enabled. Its one-minute load average was 1.68 before measurement and 1.82 afterward. All three engines ran as Linux x86-64 processes. The [runner](../run) pins the Rattle compiler image. Python 3.12.16 ran NumPy 2.5.5, pandas 3.1.2 and Polars 2.2.0.

Translation can affect each engine differently. These measurements describe warm, single-CPU execution on this machine with a narrow synthetic table. They exclude cold starts, disk I/O and parallel execution. The earlier [native Intel run](https://github.com/alexvresearch/rattle-dataframe/blob/316467e13652c25c1eb452126f054dd10a4979ba/benchmarks/README.md) and [its raw samples](results.json) are separate.

## Reproduce locally

From the repository root, run both the compiler and all three libraries through Docker. The first run downloads the pinned Linux images and caches the [Python dependencies](requirements.txt) in a Docker volume. After setup the measurement runs with networking disabled.

```sh
./run benchmark > results.json
```

Use `./run benchmark --sizes 10000 --rounds 2` for a short validation run. Progress and medians go to stderr. The JSON on stdout contains all samples, versions, input hashes, row counts and CPU probes. The revision is empty if there are uncommitted changes to the library or benchmark files.

The images target Linux x86-64 with AVX2. On Apple silicon, use a Linux VM with x86-64 translation enabled. The same architecture and CPU affinity apply to all three libraries. You do not need a local Python or Rattle installation.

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
