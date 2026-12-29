# Rattle, pandas and Polars benchmarks

[Latest comparison · Parsing shipment rows into CSV batches](workload-csv.md)

[Late shipment report](workload.md) · [One million rows before and after](paths.md) · [Runtime memory](memory.md) · [Public CSV and Parquet reports](fieldwork.md) · [Scan filter memory reuse](retention.md)

[Stable sort and grouped ranks](ranking.md) · [File joins, grouped as-of joins and compact columns](indices.md) · [Named joins, multi-file reads and time windows](series.md) · [Performance follow-up](rechecks.md) · [Slower medians against pandas](pandas.md)

[Windows, JSON Lines and input distribution](pipelines.md) · [Lazy queries, grouped reports and text](queries.md) · [File reads, peak memory and monthly reports](scan.md) · [Top-k and Parquet](workflows.md) · [Filtering](#filtering) · [Floating-point summaries](#floating-point-summaries) · [Integer grouping](#integer-grouping) · [Reproduce locally](#reproduce-locally)

The tables below show **median milliseconds (minimum–maximum)**. Lower is faster. Measurements use one logical CPU in Linux x86-64 Docker under Rosetta on an Apple M4 Pro, with pandas 3.1.2 and Polars 2.2.0. Translation can affect each engine differently. These timings do not establish native or multicore performance.

## Filtering

Each query keeps rows where `value` exceeds a threshold, computes `3 * value + key` and materializes the results in input order. The three runs use the same million input rows. Each entry covers 20 rounds at [revision 87c8ae1](https://github.com/alexvresearch/rattle-dataframe/tree/87c8ae1ebe7e9bd90a3b9f3f77c61f90edc537ea). Row counts link to the raw timings.

| Rows kept | Predicate | Rattle fused | Rattle lazy | Rattle eager | pandas | Polars |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [50,122](selective.json) | > 900 | 0.837 (0.782–0.904) | 0.695 (0.666–0.726) | 0.680 (0.643–0.792) | 1.630 (1.350–1.736) | 1.260 (1.025–1.526) |
| [499,554](transforms.json) | > 0 | 1.449 (1.334–1.538) | 3.330 (3.095–3.406) | 3.504 (3.453–3.916) | 3.038 (2.873–3.202) | 1.906 (1.782–2.091) |
| [949,500](dense.json) | > -900 | 1.884 (1.649–1.993) | 1.645 (1.495–1.739) | 2.286 (2.185–2.564) | 6.774 (6.534–7.252) | 2.332 (2.194–4.279) |

[`filter_select`](../dataframe_frame/src/selection.rt) stores matching offsets in a fixed array for up to 256 rows, then projects only those rows. At 50% selectivity it took 1.449 ms, compared with 3.330 ms for the lazy pipeline and 1.906 ms for Polars. The lazy pipeline had a lower median than the fused method at both 5% and 95%. Use a lazy query when you need an early limit.

### From CSV to projected values

The timer includes parsing the CSV from memory, converting both integer columns, filtering and materializing the projection. Rattle uses `filter_select`.

| Rows kept | Rattle | pandas | Polars |
| ---: | ---: | ---: | ---: |
| [50,122](selective.json) | 19.839 (19.100–20.355) | 34.990 (34.430–36.527) | 25.676 (25.207–28.724) |
| [499,554](transforms.json) | 20.435 (19.670–20.735) | 36.453 (35.691–43.805) | 26.755 (25.961–30.870) |
| [949,500](dense.json) | 20.832 (20.059–21.291) | 40.181 (39.328–41.308) | 26.880 (26.423–31.030) |

At the default threshold, Rattle's standalone CSV read took 18.902 (18.433–19.366) ms, close to the full query's 20.435 ms median. The in-memory filter alone took about 7% of the end-to-end time. These queries were timed separately.

## Floating-point summaries

The [default run](transforms.json) measures count, sum, minimum, maximum and mean on a preloaded `f64` column. Inputs are integers divided by 16. Every partial sum is exactly representable for these inputs, so all implementations must return identical results. This workload measures throughput. It does not test numerical accuracy under cancellation.

| Input rows | Rattle compensated | Rattle pairwise | pandas | Polars |
| ---: | ---: | ---: | ---: | ---: |
| 100,000 | 0.159 (0.147–0.188) | 0.056 (0.050–0.069) | 0.540 (0.515–0.611) | 0.117 (0.103–0.155) |
| 1,000,000 | 1.589 (1.492–1.640) | 0.549 (0.500–0.600) | 4.870 (4.711–4.987) | 1.003 (0.762–1.148) |

- [`describe_f64`](../dataframe_frame/src/group/numeric.rt) compensates for rounding in input order. A single finite check on the corrected prefix catches a nonfinite input or an overflowing addition. The method checks the input on failure to distinguish the two errors.
- [`describe_f64_pairwise`](../dataframe_frame/src/group/pairwise.rt) accumulates four independent sums and extrema and combines the sums in pairs. It checks for nonfinite values after the scan. The order can change rounding and overflow. For `[1e16, 1, -1e16, 0]`, the compensated sum is 1 and the pairwise sum is 0. See the [numeric contracts](../API.md#numeric-summaries).

### Changes since the baseline

The [baseline](before-transforms.json) used [revision 2b00ec2](https://github.com/alexvresearch/rattle-dataframe/tree/2b00ec2dacc13fa7543ad35e503fe55a0c2520ad) and 12 rounds. The [updated run](transforms.json) used 20 rounds on the same input. Engines alternate within each run. The revisions ran separately.

| One million rows | Baseline | Updated |
| --- | ---: | ---: |
| Compensated summary | 2.865 (2.653–2.985) | 1.589 (1.492–1.640) |
| Eager filter then select | 3.398 (3.211–3.670) | 3.504 (3.453–3.916) |
| Lazy filter then select | 3.172 (3.077–3.322) | 3.330 (3.095–3.406) |
| CSV read | 19.532 (19.076–21.076) | 18.902 (18.433–19.366) |
| Integer group sum | 1.618 (1.532–1.695) | 1.304 (1.233–1.359) |
| CSV to integer group sum | 21.528 (20.650–28.848) | 20.401 (20.084–21.131) |

The compensated median fell by 45%. The eager and lazy paths are unchanged and their ranges overlap across revisions. The fused filter and pairwise summary are new methods. CSV and grouping timings provide context for variation between runs.

All three threshold runs used the same compiled binary and checked all 1,760 timed results. Including warmups and separate CPU probes, the driver verified 20,610 calls. In the default filter probe, the Rattle worker used 0.14 CPU seconds over 0.252 seconds of wall time for 73 calls. Wall time includes output transfer and validation by the driver.

## Integer grouping

The following grouping tables use [revision 0fe8f88](https://github.com/alexvresearch/rattle-dataframe/tree/0fe8f88d676eca88288bf70367f1ca5ec5129797) and 12 rounds on one million rows. Click a distribution for the raw samples.

The input is an in-memory table of two signed 64-bit integers. Each engine groups by the first column, sums the second and returns the key and sum in ascending key order. Rattle calls `group_sum_i64` with overflow checks. The other engines receive values whose totals fit in 64 bits. No engine gets a prebuilt index or the range of possible keys.

| Distinct IDs | Distribution | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 1,024 | [Compact](local.json) | 1.595 (1.580–1.666) | 9.504 (9.095–9.660) | 5.330 (4.930–5.628) |
| 99,995 | [Compact](many.json) | 3.363 (3.115–3.459) | 17.051 (16.774–17.525) | 19.976 (18.315–24.061) |
| 99,995 | [Widely spaced](sparse.json) | 7.086 (6.999–7.927) | 26.042 (25.604–30.746) | 20.800 (18.829–24.500) |
| 632,406 | [Compact](million.json) | 37.279 (36.596–39.199) | 50.060 (48.541–52.851) | 50.490 (45.685–58.155) |
| 1,024 | [Stride 16,384](quoted.json) | 2.594 (2.506–2.665) | 15.210 (14.877–15.497) | 5.766 (5.535–6.109) |
| 1,024 | [Stride 16,381](collisions.json) | 2.561 (2.518–2.596) | 7.451 (7.074–7.714) | 5.541 (5.209–5.951) |

Compact IDs are sampled uniformly from consecutive integers starting at zero. Gaps can occur. The widely spaced case multiplies each ID by 1,000,003 and keeps the same row order and values. The two stride tests quote every field and use 1,024 possible IDs. Stride 16,381 forced every key into the same initial slot in the [previous implementation](https://github.com/alexvresearch/rattle-dataframe/blob/f408ea4b53c8d4dd22ce98c49d12ddd57cd5976d/src/group/integer.rt).

## CSV to group sum

This query starts with CSV in memory. The timer includes parsing the fields, converting them to two integer columns, materializing the table and computing the same sorted totals.

| Distinct IDs | Distribution | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 1,024 | [Compact](local.json) | 20.536 (20.378–20.763) | 58.695 (57.393–59.854) | 29.917 (29.302–31.786) |
| 99,995 | [Compact](many.json) | 23.910 (23.649–24.929) | 51.869 (50.061–53.442) | 49.030 (47.479–52.021) |
| 99,995 | [Widely spaced](sparse.json) | 33.396 (32.951–33.838) | 64.300 (61.688–67.662) | 51.921 (48.525–57.070) |
| 632,406 | [Compact](million.json) | 62.563 (57.634–66.024) | 91.784 (84.980–99.496) | 81.961 (75.110–95.054) |
| 1,024 | [Stride 16,384](quoted.json) | 25.568 (25.185–26.370) | 81.716 (80.287–86.341) | 41.543 (40.008–43.673) |
| 1,024 | [Stride 16,381](collisions.json) | 25.797 (25.410–27.471) | 76.838 (75.456–79.609) | 41.454 (40.009–46.898) |

## Integer grouping before and after

The [previous revision](https://github.com/alexvresearch/rattle-dataframe/tree/f408ea4b53c8d4dd22ce98c49d12ddd57cd5976d) ran the same benchmark on the same 99,995-key input. The CSV and compiler settings were identical. These [before](previous.json) and [after](many.json) runs were separate, with all three engines interleaved within each run.

| Query | Before | After |
| --- | ---: | ---: |
| Integer group sum | 29.215 (28.637–30.930) | 3.363 (3.115–3.459) |
| Generic group sum | 27.777 (27.251–28.707) | 30.261 (29.399–30.722) |
| CSV to integer group sum | 46.481 (45.829–48.423) | 23.910 (23.649–24.929) |

Only `group_sum_i64` changed. The generic `group_sum` API still uses an ordered map and supports any ordered key. Differences between its two runs indicate measurement variability.

## Environment

The local Docker runs used Colima with eight virtual CPUs, Python 3.12.16, NumPy 2.5.5, pandas 3.1.2 and Polars 2.2.0. The [runner](../run) pins the Rattle compiler. The driver and its child shared one logical CPU with one Polars worker. For the compact 99,995-key case, the one-minute VM load average was 1.48 before measurement and 1.37 afterward.

In a separate probe of that query, the Rattle worker used 0.21 CPU seconds over 0.254 seconds of wall time for 63 calls. The driver performed output checks outside the timed query. The group-only median was about 14% of the CSV-to-sum median.

The six earlier grouping runs used the same compiled binary. All 1,428 timed comparisons passed, with 14,870 calls checked including warmups and CPU probes. The [earlier CSV baseline](baseline.json) and [older native Intel measurements](results.json) used different code and are excluded from these tables.

## How it works

The [Polars CSV reader](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-io/src/csv/read/parser.rs) tracks field positions and processes projected columns in batches. Its [in-memory grouping code](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-core/src/frame/group_by/hashing.rs) uses hash table entries to look up groups.

- [`csv::parse_with`](../src/csv/typed.rt) scans UTF-8 bytes for CSV delimiters, reuses a vector of borrowed fields and converts each record into the requested row type. Quoted fields can contain commas and newlines. Records with doubled quotes use the full decoder. The measurement includes conversion into a table of integer pairs.
- [`group_sum_i64`](../dataframe_frame/src/group/integer.rt) keeps up to 4,097 pages around the first key. Each page covers 128 IDs and is allocated on its first use. Reading those pages in order gives sorted totals. Distant IDs use a growing hash table with linear probing. If any distant keys occur, the method sorts the combined output. The number of distinct distant keys determines how much memory the hash table uses.
- [`group_sum`](../dataframe_frame/src/lib.rt) accepts any ordered key. It updates existing entries in place. Both methods are [proved](../API.md#proofs) to give the same totals. Both stop on the first overflowing addition.

## Reproduce locally

Run the commands from the repository root with Docker. The first run downloads the pinned Linux x86-64 images and caches [Python dependencies](requirements.txt) in a Docker volume. Measurement runs with networking disabled.

For filtering and summaries, use revision `87c8ae1`.

```sh
./run benchmark --rounds 20 > transforms.json
./run benchmark --rounds 20 --sizes 1000000 --threshold 900 > selective.json
./run benchmark --rounds 20 --sizes 1000000 --threshold -900 > dense.json
```

For the earlier grouping tables, use revision `0fe8f88`.

```sh
./run benchmark > default.json
./run benchmark --sizes 1000000 --quoted --key-stride 16384 > quoted.json
./run benchmark --sizes 1000000 --quoted --key-stride 16381 > collisions.json
./run benchmark --sizes 1000000 --keys 100000 > many.json
./run benchmark --sizes 1000000 --keys 100000 --key-stride 1000003 > sparse.json
./run benchmark --sizes 1000000 --keys 1000000 > million.json
```

For a short check, use `./run benchmark --sizes 10000 --rounds 2`. The driver sends progress to stderr and JSON to stdout. The JSON includes every sample, software versions, input hashes, output counts and CPU probes.

## Workloads

The [driver](compare.py) uses NumPy's `default_rng(12345)` to generate two signed 64-bit columns. It samples keys uniformly from 0 through 1,023 by default and values from −1,000 through 1,000. The CSV has a header, LF line endings and no missing fields. Each engine gets the same input.

1. **CSV read** parses the in-memory CSV into a table of integer pairs. Rattle receives a UTF-8 string. pandas and Polars read bytes with explicit integer schemas. All three materialize the full table.
2. **Group sum** groups the preloaded table by `key` and returns the key and sum of `value` in ascending key order. pandas uses sorted groups. Polars aggregates and sorts in a lazy query ending in `collect()`.
3. **CSV to group sum** includes the read, conversion and grouping in one timed operation.
4. **Filter and project** materializes `3 * value + key` in input order for rows with `value > threshold`. The threshold defaults to zero. Rattle runs the fused, eager and lazy methods. Polars collects a lazy query and pandas uses a boolean mask and Series arithmetic.
5. **CSV to filter and project** includes parsing and integer conversion in the same timed operation as the filter and projection.
6. **Floating-point summary** computes count, sum, minimum, maximum and mean on a preloaded column of exact binary fractions, `value / 16`. Rattle measures compensated and four-lane summation separately, pandas uses five Series reductions and Polars selects five aggregate expressions.

## Timing and validation

The [Rattle worker](query.rt) is compiled with `-O3 --unproved` and runs in a persistent process. It uses `Instant`. Python uses `perf_counter_ns`. Each query runs twice to warm up. The starting engine rotates every round. The measurements include result materialization and exclude compilation, startup, disk reads, interprocess communication and validation.

The reference implementation uses Python's CSV reader and integer arithmetic. After each call, the driver checks every output value, its position and the array shape and type after conversion. An error aborts the run. Separate CPU probes include communication and validation in wall time. They do not enter the medians.
