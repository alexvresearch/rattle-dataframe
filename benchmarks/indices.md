# File joins, grouped as-of joins and compact columns

[Benchmarks](README.md) · [200k results](indices-200k.json) · [1M results](indices-1m.json) · [Slower runs](pandas.md) · [Reproduce](#reproduce)

For one million readings, matching the most recent observation at each
site took **7.25 ms** on globally ordered inputs. pandas took **21.33 ms**
and Polars **23.08 ms**. Ordering changes the comparison. With each
site stored contiguously, Polars led both time joins at that size.

Tables show median **repeat milliseconds** on one Linux x86-64 Docker CPU
under Rosetta. Lower is faster. **†** marks any Rattle median above
pandas in the same run, including comparisons with overlapping ranges.
Dashes indicate an inapplicable operation. [First calls](#first-calls)
and [peak memory](#peak-memory) are separate.

## File joins

Each [left join](../docs/file-joins.md) opens a Parquet file with N
rows, reads both columns, builds the right index once and retains the
ordered result. Input preparation is outside the timer. All queries
preserve left order and the original order of duplicate matches.
Every eighth fact has no match.

| Rows | Workload | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 200,000 | 16 regular keys | 2.356 | 5.889 | 3.953 |
| 200,000 | N regular keys | 3.335 | 11.993 | 6.917 |
| 200,000 | N irregular keys | 7.099 | 13.655 | 7.259 |
| 200,000 | 4,608 rows, duplicates | 2.904 | 7.180 | 4.090 |
| 1,000,000 | 16 regular keys | 16.342 | 19.644 | 15.654 |
| 1,000,000 | N regular keys | 29.954 | 72.182 | 43.398 |
| 1,000,000 | N irregular keys | 71.350 | 79.639 | 41.738 |
| 1,000,000 | 4,608 rows, duplicates | 19.224 | 27.317 | 16.131 |

The regular cases use equally spaced signed keys. A compact index
uses their greatest common divisor to map exact grid positions to slots.
Off-grid probes miss. If the table would need more than two slots per
right row, the index falls back to hashing. The irregular case permutes
40-bit keys and exercises that fallback. At 1M rows the regular index
took 29.95 ms and the irregular one 71.35 ms. Polars took 41.74 ms on the
irregular case.

The duplicate table has 4,096 distinct keys, of which 512 occur twice.
One million facts produce 1,109,568 rows. The [fixture](probe.py)
uses uncompressed PLAIN Parquet and 16,384-row groups. The number of
groups changes with N. The timer includes reading and output construction,
so elapsed times cover the full query.

## Grouped as-of joins

Each side has N rows, 64 sites and integer timestamps. Both layouts
contain the same observations, ordered within each site. The
[tolerance](../docs/asof.md) is four ticks inclusive. Right timestamps
are eleven ticks apart. The timing fixture avoids equidistant ties.
[Separate tests](../tests/grouped_asof.rt) cover ties, nulls and extrema.

| Rows | Workload | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 200,000 | Grouped, backward | 3.583 | 16.772 | 5.017 |
| 200,000 | Grouped, nearest | 3.731 | 21.997 | 5.750 |
| 200,000 | Interleaved, backward | 0.909 | 7.018 | 5.858 |
| 200,000 | Interleaved, nearest | 4.171 | 9.484 | 6.456 |
| 1,000,000 | Grouped, backward | 24.037 | 71.082 | 20.936 |
| 1,000,000 | Grouped, nearest | 24.574 | 96.412 | 23.593 |
| 1,000,000 | Interleaved, backward | 7.247 | 21.326 | 23.083 |
| 1,000,000 | Interleaved, nearest | 26.723 | 40.903 | 27.172 |

- **Grouped.** Each site's rows are contiguous. [pandas merge_asof](https://pandas.pydata.org/docs/reference/api/pandas.merge_asof.html)
  needs globally sorted times, so its timer includes two stable sorts
  and restoration of left order. Rattle consumes the input batches and
  verifies per-key ordering. [Polars join_asof](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.join_asof.html)
  receives preordered groups with sortedness checking disabled.
- **Interleaved.** Both sides are already in global time order. No
  engine needs a sort. A backward join with one nearby integer key can
  track just the last eligible right row per key. Other inputs use
  per-group cursors and an index of ordered right rows. The scan API
  keeps the index to support later batches.

## Compact nullable columns

Each table has a dense `Int64` ID and a nullable `Int64` score. Every
thirteenth score is missing. The default Rattle path uses
[packed storage](../docs/compact.md). Expanded uses `RecordBatch`.

| Rows | Workload | Rattle | Expanded | Visitor | Reuse | pandas | Polars |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 200,000 | IPC read and sum | 0.602 | 1.111 | 0.708 | 0.424 | 1.877 | 2.342 |
| 200,000 | Parquet read and sum | 1.345 | 1.404 | 0.913 | — | 3.638 | 3.293 |
| 200,000 | Random gather and sum | 0.674 | 0.511 | — | — | 1.797 | 1.091 |
| 200,000 | Nullable addition | 0.531 | 0.334 | — | — | 0.663 | 0.402 |
| 200,000 | Pack and unpack | 0.682 | — | — | 0.649 | 0.710 | 0.791 |
| 1,000,000 | IPC read and sum | 4.822 | **9.004 †** | 4.157 | 3.522 | 5.183 | 6.461 |
| 1,000,000 | Parquet read and sum | 7.927 | 10.943 | 6.049 | — | 11.220 | 10.539 |
| 1,000,000 | Random gather and sum | 8.025 | 7.512 | — | — | 8.496 | 4.966 |
| 1,000,000 | Nullable addition | 1.583 | **4.144 †** | — | — | 3.167 | 0.369 |
| 1,000,000 | Pack and unpack | **4.588 †** | — | — | 2.031 | 3.318 | 3.223 |

- **Reads.** Load and retain both columns and sum present scores.
  IPC V5 and Parquet V1 are uncompressed. The visitor computes the
  same sum but releases each expanded batch. Its validation time is
  removed before reporting elapsed time. IPC reuse opens and validates
  the file again, overwriting buffers retained from the first call.
  Expanded IPC must populate two million individual nullable values at
  1M rows. Its two vectors occupy about 30.5 MiB versus 15.4 MiB of
  packed values and validity. The result lifetime matters, as the visitor
  can release its first batch before reading the second.
- **Random access.** Materialize one gather with replacement per input
  row and sum it. The positions are built outside the timer. At 1M
  rows the packed and pandas repeat ranges overlap.
- **Addition.** Materialize `score + id`, propagating nulls. Rattle
  checks integer overflow in row order. Inputs fit in range. At 1M
  rows the packed path took 1.58 ms, the expanded path 4.14 ms,
  pandas 3.17 ms and Polars 0.37 ms. Expanded output writes roughly
  twice as many bytes per nullable integer as packed output.
- **Conversion.** Rattle packs a nullable vector then expands into
  either a new vector or the original allocation. The latter drops
  the requirement to keep the input untouched. The Python engines
  convert NumPy values and a Boolean mask through Arrow-backed arrays
  and back. They can share contiguous input values. Starting layouts
  differ. Fresh allocation took 4.59 ms against 3.32 ms for pandas.
  Reusing the vector took 2.03 ms.

## Aligned joins

Both inputs contain the same sorted unique keys. Rattle's regular
borrowed-input join returns an independent table. Moved consumes both
inputs. A [view](../docs/named-joins.md) borrows aligned columns and
leaves both inputs usable. Each path validates the full output.

| Rows | Workload | Rattle | Moved | View | pandas | Polars |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 200,000 | Sorted inner join | 0.543 | 0.279 | 0.291 | 1.689 | 7.503 |
| 1,000,000 | Sorted inner join | **10.752 †** | 1.440 | 1.430 | 3.136 | 81.956 |

At 1M rows, allocating a separate result copies three expanded
columns, about 46 MiB. The view and consuming call can skip those
copies. Calling `into_batch()` on a borrowed view incurs the copy later.

## Changes at one million rows

[Baseline](indices-before-1m.json) · [Intermediate run](indices-tuning-1m.json) · [Final run](indices-1m.json)

| Query | Before | After | Change |
| --- | ---: | ---: | ---: |
| IPC read and sum | **7.345 †** | 4.822 | -34.3% |
| Parquet read and sum | **11.916 †** | 7.927 | -33.5% |
| Nullable addition | 3.162 | 1.583 | -49.9% |
| Nullable addition (expanded) | **5.111 †** | **4.144 †** | -18.9% |
| Pack and unpack | **5.875 †** | **4.588 †** | -21.9% |
| Interleaved, backward | **25.492 †** | 7.247 | -71.6% |

The Parquet decoder writes fixed-width words in one pass and counts
validity bits in the packed levels. Column conversion builds validity
one byte at a time. Integer arithmetic writes results from borrowed
inputs and skips broadcasting for equal lengths. An intermediate run
put packed addition at 4.20 ms, up from 3.16 ms. The equal-length loop
brought it to 1.58 ms. These changes span several commits. Separate
runs also include machine variation.

## First calls

Median milliseconds on the first query in a fresh process. The columns
use the default Rattle path from each table. Imports, input generation
and process startup are excluded. Files may already be in the page cache.

| Workload | Rattle 200k | pandas 200k | Polars 200k | Rattle 1M | pandas 1M | Polars 1M |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 regular keys | 11.147 | 94.688 | 110.122 | 25.133 | 110.046 | 123.499 |
| N regular keys | 12.334 | 97.945 | 113.399 | 41.051 | 174.934 | 170.191 |
| N irregular keys | 17.746 | 102.263 | 119.842 | 95.124 | 176.908 | 162.148 |
| 4,608 rows, duplicates | 11.379 | 96.104 | 108.409 | 28.628 | 126.113 | 126.912 |
| Grouped, backward | 8.723 | 49.626 | 32.950 | 34.785 | 106.932 | 55.924 |
| Grouped, nearest | 8.377 | 61.078 | 34.851 | 32.553 | 133.306 | 59.291 |
| Interleaved, backward | 3.839 | 39.029 | 34.904 | 11.241 | 51.239 | 57.421 |
| Interleaved, nearest | 9.545 | 44.823 | 34.370 | 33.219 | 81.959 | 60.813 |
| IPC read and sum | 4.130 | 34.159 | 63.896 | 8.957 | 38.911 | 69.105 |
| Parquet read and sum | 6.355 | 95.508 | 77.369 | 14.706 | 104.400 | 86.927 |
| Random gather and sum | 1.730 | 9.497 | 12.357 | 9.545 | 15.330 | 15.905 |
| Nullable addition | 1.382 | 4.626 | 1.937 | 3.851 | 7.158 | 3.160 |
| Pack and unpack | **1.716 †** | 1.194 | 360.897 | **7.041 †** | 4.188 | 344.895 |
| Sorted inner join | 4.147 | 32.371 | 37.124 | 14.608 | 33.448 | 126.538 |

## Peak memory

Median process high-water mark in MiB after first-call validation.
Includes the runtime, inputs and validation. The figures are not a
measure of retained table bytes. Rattle had higher peak process memory
than pandas in every million-row case. At that size the compact IPC read
used 273.4 MiB compared with 289.2 MiB expanded and 179.6 MiB for pandas.

| Workload | Rattle 200k | pandas 200k | Polars 200k | Rattle 1M | pandas 1M | Polars 1M |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 regular keys | **268.4 †** | 185.1 | 120.7 | **305.8 †** | 225.4 | 141.0 |
| N regular keys | **276.1 †** | 197.0 | 134.7 | **343.9 †** | 295.9 | 198.7 |
| N irregular keys | **278.9 †** | 196.9 | 134.8 | **370.7 †** | 297.5 | 198.8 |
| 4,608 rows, duplicates | **270.7 †** | 192.8 | 122.5 | **311.9 †** | 260.3 | 145.2 |
| Grouped, backward | **285.0 †** | 181.4 | 116.5 | **388.4 †** | 330.4 | 188.0 |
| Grouped, nearest | **284.5 †** | 181.2 | 115.9 | **387.9 †** | 339.3 | 187.4 |
| Interleaved, backward | **281.6 †** | 158.6 | 114.4 | **372.9 †** | 233.0 | 174.4 |
| Interleaved, nearest | **284.5 †** | 164.4 | 114.3 | **387.9 †** | 255.2 | 174.3 |
| IPC read and sum | **261.2 †** | 167.2 | 109.4 | **273.4 †** | 179.6 | 128.8 |
| Parquet read and sum | **262.2 †** | 181.5 | 112.5 | **274.6 †** | 211.6 | 126.2 |
| Random gather and sum | **265.8 †** | 171.9 | 113.8 | **299.3 †** | 205.1 | 144.9 |
| Nullable addition | **262.9 †** | 169.3 | 110.9 | **284.5 †** | 191.7 | 129.3 |
| Pack and unpack | **274.2 †** | 168.1 | 195.9 | **337.2 †** | 186.6 | 217.5 |
| Sorted inner join | **279.3 †** | 150.6 | 108.9 | **364.7 †** | 178.5 | 194.9 |

## Reproduce

```sh
for rows in 200000 1000000; do
  ./run benchmark --series --rows "$rows" --batch 16384 --rounds 5 --cases \
    packed_ipc packed_parquet packed_access packed_expr packed_convert \
    probe_small probe_large probe_duplicate matchtime_grouped_backward \
    matchtime_grouped_nearest matchtime_interleaved_backward \
    matchtime_interleaved_nearest probe_irregular joins_dense
done
python3 benchmarks/audit.py --metric repeat
python3 benchmarks/audit.py --metric first
python3 benchmarks/audit.py --metric rss
```

[Source revision](https://github.com/alexvresearch/rattle-dataframe/tree/7158a8dec0632b6be844918d39f18e8f117062f8).
The [driver](series.py) ran on an Apple M4 Pro using Docker and
Rosetta, Linux amd64, Rattle `-O3`, Python 3.12.16, pandas 3.1.2,
Polars 2.2.0 and PyArrow 27.0.0. The runner pins one CPU and limits
thread pools. Native and multicore results can differ.

One warmup and five measured rounds rotate the engine order. Each
fresh child runs two queries and validates both against an independent
reference. Checks cover order, values and nulls. Each scale checks
624 query results including warmups. The JSON files contain the samples,
ranges, revisions, binary and fixture hashes and environment details.
