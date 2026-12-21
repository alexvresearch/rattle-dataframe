# Rattle, pandas and Polars benchmarks

On one million rows with 99,995 distinct integer IDs, Rattle computed sorted sums in **3.36 ms**. pandas took **17.05 ms** and Polars took **19.98 ms**. When the same IDs were spaced 1,000,003 apart, Rattle took **7.09 ms**. The key range affects which part of the implementation handles each group.

[Measured revision](https://github.com/alexvresearch/rattle-dataframe/tree/0fe8f88d676eca88288bf70367f1ca5ec5129797) · [Reproduce locally](#reproduce-locally) · [Timing and validation](#timing-and-validation)

## Integer grouping

All queries below use one million rows. Entries show **median milliseconds (minimum–maximum)** over 12 rounds. Lower is faster. Click a distribution for the raw samples.

The input is an in-memory table of two signed 64-bit integers. Each engine groups by the first column, sums the second and returns the key and sum in ascending key order. Rattle calls `group_sum_i64` with overflow checks. The other engines receive values whose totals fit in 64 bits. No engine gets a prebuilt index or the range of possible keys.

The local Docker runs used one logical CPU on an Apple M4 Pro. All three engines ran as Linux x86-64 processes under Rosetta. Translation can affect each engine differently, and the results do not establish native or multicore performance.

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

## Before and after

The [previous revision](https://github.com/alexvresearch/rattle-dataframe/tree/f408ea4b53c8d4dd22ce98c49d12ddd57cd5976d) ran the same benchmark on the same 99,995-key input. The CSV and compiler settings were identical. These [before](previous.json) and [after](many.json) runs were separate, with all three engines interleaved within each run.

| Query | Before | After |
| --- | ---: | ---: |
| Integer group sum | 29.215 (28.637–30.930) | 3.363 (3.115–3.459) |
| Generic group sum | 27.777 (27.251–28.707) | 30.261 (29.399–30.722) |
| CSV to integer group sum | 46.481 (45.829–48.423) | 23.910 (23.649–24.929) |

Only `group_sum_i64` changed. The generic `group_sum` API still uses an ordered map and supports any ordered key. Differences between its two runs indicate measurement variability.

## Other workloads

The [default run](local.json) uses 1,024 possible keys. Rattle uses lazy evaluation for filter and project. The samples also include the eager version.

| Rows | Query | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 1,000,000 | CSV read | 19.115 (18.736–19.924) | 50.499 (49.600–55.559) | 24.420 (24.039–26.883) |
| 1,000,000 | Group sum | 1.595 (1.580–1.666) | 9.504 (9.095–9.660) | 5.330 (4.930–5.628) |
| 1,000,000 | CSV to group sum | 20.536 (20.378–20.763) | 58.695 (57.393–59.854) | 29.917 (29.302–31.786) |
| 1,000,000 | Filter and project | 3.193 (2.953–3.619) | 2.903 (2.703–3.799) | 1.940 (1.788–2.355) |
| 1,000,000 | Floating-point summary | 2.793 (2.666–2.867) | 4.745 (4.657–4.922) | 0.909 (0.744–1.106) |
| 100,000 | CSV read | 1.868 (1.845–1.924) | 5.661 (5.361–5.811) | 2.868 (2.685–3.089) |
| 100,000 | Group sum | 0.161 (0.157–0.173) | 1.117 (1.046–1.472) | 0.890 (0.805–1.196) |
| 100,000 | CSV to group sum | 2.019 (1.914–2.101) | 7.161 (6.754–7.728) | 4.015 (3.416–4.491) |
| 100,000 | Filter and project | 0.273 (0.261–0.307) | 0.518 (0.467–0.599) | 0.316 (0.282–0.533) |
| 100,000 | Floating-point summary | 0.275 (0.260–0.322) | 0.542 (0.496–0.593) | 0.120 (0.108–0.149) |

## Environment

The local Docker runs used Colima with eight virtual CPUs, Python 3.12.16, NumPy 2.5.5, pandas 3.1.2 and Polars 2.2.0. The [runner](../run) pins the Rattle compiler. The driver and its child shared one logical CPU with one Polars worker. For the compact 99,995-key case, the one-minute VM load average was 1.48 before measurement and 1.37 afterward.

In a separate probe of that query, the Rattle worker used 0.21 CPU seconds over 0.254 seconds of wall time for 63 calls. The driver performed output checks outside the timed query. The group-only median was about 14% of the CSV-to-sum median.

The six runs used the same compiled binary. All 1,428 timed comparisons passed, with 14,870 calls checked including warmups and CPU probes. The [earlier CSV baseline](baseline.json) and [older native Intel measurements](results.json) used different code and are excluded from these tables.

## How it works

The [Polars CSV reader](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-io/src/csv/read/parser.rs) tracks field positions and processes projected columns in batches. Its [in-memory grouping code](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-core/src/frame/group_by/hashing.rs) uses hash table entries to look up groups.

- [`csv::parse_with`](../src/csv/typed.rt) scans UTF-8 bytes for CSV delimiters, reuses a vector of borrowed fields and converts each record into the requested row type. Quoted fields can contain commas and newlines. Records with doubled quotes use the full decoder. The measurement includes conversion into a table of integer pairs.
- [`group_sum_i64`](../src/group/integer.rt) keeps up to 4,097 pages around the first key. Each page covers 128 IDs and is allocated on its first use. Reading those pages in order gives sorted totals. Distant IDs use a growing hash table with linear probing. If any distant keys occur, the method sorts the combined output. The number of distinct distant keys determines how much memory the hash table uses.
- [`group_sum`](../src/lib.rt) accepts any ordered key. It updates existing entries in place and has an [AnTT specification](../specs/Lib.antt). The specialized integer method has differential tests against it. Both stop on the first overflowing addition.

## Reproduce locally

Run the commands from the repository root with Docker. The first run downloads the pinned Linux x86-64 images and caches [Python dependencies](requirements.txt) in a Docker volume. Measurement runs with networking disabled.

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
4. **Filter and project** materializes `3 * value + key` in input order for rows with positive values. Rattle and Polars collect lazy queries. pandas uses a boolean mask and Series arithmetic.
5. **Floating-point summary** computes count, sum, minimum, maximum and mean on a preloaded column of exact binary fractions, `value / 16`. Rattle uses compensated summation, pandas uses five Series reductions and Polars selects five aggregate expressions.

## Timing and validation

The [Rattle worker](query.rt) is compiled with `-O3 --unproved` and runs in a persistent process. It uses `Instant`. Python uses `perf_counter_ns`. Each query runs twice to warm up. The starting engine rotates every round. The measurements include result materialization and exclude compilation, startup, disk reads, interprocess communication and validation.

The reference implementation uses Python's CSV reader and integer arithmetic. After each call, the driver checks every output value, its position and the array shape and type after conversion. An error aborts the run. Separate CPU probes include communication and validation in wall time. They do not enter the medians.
