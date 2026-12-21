# Rattle, pandas and Polars benchmarks

On one million rows with 1,024 integer keys, Rattle read CSV and computed sorted group totals in **19.53 ms**. Polars took **29.91 ms** and pandas took **49.43 ms**. Rattle's specialized grouping method works best when keys repeat frequently. With nearly 100,000 distinct keys, both other libraries grouped faster.

[Samples](local.json) · [Measured code](https://github.com/alexvresearch/rattle-dataframe/tree/19955a7bb8680fa1e8f953a98f86253c2d5afa85) · [Key distribution](#key-distribution) · [Reproduce locally](#reproduce-locally)

## Results

Each entry gives **median milliseconds (minimum–maximum)** across 12 rounds on one logical CPU. Lower is faster. All three libraries ran as Linux x86-64 processes under Rosetta on an Apple M4 Pro. Translation can affect each engine differently.

| Rows | Query | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 1,000,000 | CSV read | 18.310 (17.970–19.083) | 40.787 (40.320–41.395) | 25.076 (23.886–27.174) |
| 1,000,000 | Group sum | 1.874 (1.818–1.922) | 9.542 (9.254–9.932) | 5.285 (5.172–5.647) |
| 1,000,000 | CSV to group sum | 19.534 (19.285–20.429) | 49.427 (48.546–50.620) | 29.913 (29.333–31.145) |
| 1,000,000 | Filter and project | 3.398 (3.208–3.835) | 3.004 (2.900–4.250) | 1.996 (1.851–2.471) |
| 1,000,000 | Floating-point summary | 2.815 (2.680–2.849) | 4.484 (4.315–4.578) | 0.962 (0.756–1.126) |
| 100,000 | CSV read | 1.817 (1.792–1.832) | 4.499 (4.311–4.810) | 2.797 (2.560–3.072) |
| 100,000 | Group sum | 0.202 (0.197–0.234) | 1.135 (1.078–1.514) | 0.930 (0.808–1.233) |
| 100,000 | CSV to group sum | 1.916 (1.807–1.984) | 6.181 (5.571–6.512) | 3.863 (3.395–4.320) |
| 100,000 | Filter and project | 0.298 (0.284–0.332) | 0.515 (0.461–0.535) | 0.306 (0.279–0.405) |
| 100,000 | Floating-point summary | 0.277 (0.271–0.294) | 0.505 (0.492–0.519) | 0.119 (0.103–0.129) |

The table uses `group_sum_i64` for grouping and `lazy()` for filtering. At one million rows, generic `group_sum` took 9.115 (8.516–9.571) ms and the eager filter took 3.654 (3.494–4.032) ms.

## Before and after

The [baseline](baseline.json) used the same input bytes and compiler settings at [b5ee22a](https://github.com/alexvresearch/rattle-dataframe/tree/b5ee22a531447846ad0033705b2fc6eac2c6307d). The runs were separate. Each one interleaved Rattle, pandas and Polars.

| One million rows | Before | After |
| --- | ---: | ---: |
| Generic `group_sum` | 16.333 (15.617–16.665) | 9.115 (8.516–9.571) |
| CSV to group sum | 74.024 (72.685–75.430) | 19.534 (19.285–20.429) |

The earlier CSV query created a table of strings, converted every field to an integer and used generic grouping. The new query uses `csv::parse_with` and `group_sum_i64`. This comparison measures the whole change. There was no separate read-only timer in the baseline.

## Key distribution

All three additional runs used one million rows. The first two quote both numeric fields and multiply the keys by a constant. The last uses unquoted fields with 99,995 distinct keys sampled from 100,000 possible IDs.

| Dataset | Query | Rattle | pandas | Polars |
| --- | --- | ---: | ---: | ---: |
| [Stride 16,384](quoted.json) | CSV read | 22.578 (22.047–22.906) | 69.957 (69.264–70.636) | 36.457 (34.352–37.649) |
| [Stride 16,384](quoted.json) | Group sum | 2.101 (1.974–2.135) | 14.663 (14.316–15.279) | 5.452 (5.042–5.765) |
| [Stride 16,384](quoted.json) | CSV to group sum | 23.726 (23.462–24.526) | 81.017 (79.992–83.370) | 41.127 (39.765–43.393) |
| [Stride 16,381](collisions.json) | CSV read | 22.584 (22.039–23.106) | 69.603 (68.544–70.782) | 35.342 (34.604–37.254) |
| [Stride 16,381](collisions.json) | Group sum | 10.985 (10.613–11.171) | 7.442 (7.250–8.005) | 5.541 (5.391–6.021) |
| [Stride 16,381](collisions.json) | CSV to group sum | 31.881 (30.973–32.097) | 76.417 (75.945–77.536) | 40.367 (39.920–43.509) |
| [100,000 IDs](many.json) | CSV read | 19.599 (19.420–19.964) | 35.311 (34.405–38.783) | 29.173 (27.864–31.674) |
| [100,000 IDs](many.json) | Group sum | 31.136 (30.451–34.315) | 17.951 (17.271–18.944) | 21.965 (19.200–27.104) |
| [100,000 IDs](many.json) | CSV to group sum | 47.825 (46.986–49.212) | 52.703 (51.457–55.621) | 48.972 (46.583–55.804) |

At stride 16,381 all keys map to the same slot. The ordered map handles every key except the first. Grouping alone takes longer than Polars, although the full CSV query still finishes faster. With 100,000 possible IDs the full query ranges overlap, so the comparison with Polars is inconclusive.

## Environment

The local Docker runs used Colima with eight virtual CPUs, Python 3.12.16, NumPy 2.5.5, pandas 3.1.2 and Polars 2.2.0. The [runner](../run) pins the Rattle compiler. The driver and its child shared one logical CPU with one Polars worker. The default run's one-minute VM load average was 0.89 before measurement and 0.99 afterward.

For the million-row default case, a separate Rattle probe used 0.25 CPU seconds over 0.254 seconds of wall time for 13 CSV-to-sum queries. The in-memory group median was about 10% of the full query median. The isolated CSV read cost more than grouping.

The four optimized runs used the same compiled binary and passed all 1,020 timed comparisons, with 12,628 calls checked including warmups and probes. The [older native Intel measurements](results.json) used earlier code and are excluded from these tables.

## How it works

The [Polars CSV reader](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-io/src/csv/read/parser.rs) tracks field positions and processes projected columns in batches. Its [in-memory grouping code](https://github.com/pola-rs/polars/blob/py-2.2.0/crates/polars-core/src/frame/group_by/hashing.rs) uses hash table entries to look up groups. These are two useful points of comparison for Rattle's row-based API.

- [`csv::parse_with`](../src/csv/typed.rt) scans UTF-8 bytes for CSV delimiters, reuses a vector of borrowed fields and converts each record into the requested row type. Quoted fields can contain commas and newlines. Records with doubled quotes use the full decoder. The measurement includes conversion into a table of integer pairs.
- [`group_sum_i64`](../src/group/integer.rt) keeps a key and its checked total together in a table of up to 16,384 slots. It maps signed keys to unsigned positions, takes the remainder modulo 16,381 and masks the result to fit. The first key keeps its slot. Other keys that land there use an ordered map. Sorting the result produces ascending keys.
- [`group_sum`](../src/lib.rt) accepts any ordered key. It updates existing entries in place and has an [AnTT specification](../specs/Lib.antt). The specialized integer method has differential tests against it. Both stop on the first overflowing addition.

## Reproduce locally

Run the commands from the repository root with Docker. The first run downloads the pinned Linux x86-64 images and caches [Python dependencies](requirements.txt) in a Docker volume. Measurement runs with networking disabled.

```sh
./run benchmark > default.json
./run benchmark --sizes 1000000 --quoted --key-stride 16384 > quoted.json
./run benchmark --sizes 1000000 --quoted --key-stride 16381 > collisions.json
./run benchmark --sizes 1000000 --keys 100000 > many.json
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
