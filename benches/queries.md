# Lazy file queries, grouped reports and text filters

[All benchmarks](README.md) · [100,000 rows](queries-100k.json) · [1,000,000 rows](queries-1m.json) · [Reproduce](#reproduce)

At one million rows, the [lazy scan](../docs/scans.md) read 0.63% of the
Parquet file. It fetched exactly the same bytes as the hand-written
visitor. Polars had the fastest repeat for the two-key report. pandas
was fastest for text stored as strings. Rattle's categorical path was
faster on the same labels when the dictionary already existed.

Times are medians of eight rounds. Parentheses give the minimum and
maximum repeat times. **First** measures the first query after imports
and input preparation in a fresh process. **Repeat** measures a second
call in that process. **Peak RSS** is the median process high-water mark
through the first result, including runtime, libraries and input setup.
Rattle had higher absolute peak RSS than both Python implementations on
all three workloads.

## Project 512 scores from Parquet

| Method | 100k repeat (ms) | 1M repeat (ms) | 1M first (ms) | 1M peak RSS (MiB) |
| --- | ---: | ---: | ---: | ---: |
| Rattle full read | 3.466 (3.180–3.651) | 49.923 (44.968–52.603) | 61.654 | 439.8 |
| Rattle visitor | 0.173 (0.121–0.215) | 0.333 (0.305–0.376) | 5.520 | 259.8 |
| Rattle Scan | 0.332 (0.300–0.391) | 0.458 (0.421–0.572) | 8.027 | 260.4 |
| pandas | 2.418 (2.105–3.128) | 5.421 (4.881–6.320) | 105.614 | 191.2 |
| Polars | 2.564 (2.143–2.806) | 3.162 (2.678–3.413) | 121.469 | 95.2 |

Each uncompressed Parquet V1 file has six Int64 columns, statistics
and 16,384 rows per full group. For row `i`, `id = i` and
`score = (17 * i) % 1009 + 1`. Four unused columns hold copies of `id`.
The timer starts before opening the cached file. The query returns the
first 512 scores in input order where `N // 2 <= id < 3 * N // 4`.

| Rows | Row groups | Candidate groups | Groups read to limit | Full bytes | Visitor bytes | Scan bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100,000 | 7 | 2 | 1 | 4,808,311 | 267,387 | 267,387 |
| 1,000,000 | 62 | 16 | 1 | 48,068,403 | 302,081 | 302,081 |

The Rattle full read decodes every column and group. The explicit
visitor requests `id` and `score` with an inclusive range and stops in
the matching row group. `Scan` derives those inputs from the query,
evaluates both filters and applies the limit. At 1M it saved 47,766,322
bytes against a full read and took 0.126 ms longer than the visitor.

pandas uses PyArrow with column selection and filters, then takes
`head(512)`. Polars uses `scan_parquet` with a filter, projection and
head before collection. Rattle copies the 512 scores into a vector
inside the timer. The Python timers stop at the resulting table. Byte
counts measure bytes returned by Rattle reads, including the footer.
The driver independently calculates the expected total from PyArrow
metadata. It does not instrument the Python engines' reads.

## Sum, count and mean by two keys

| Method | 100k repeat (ms) | 1M repeat (ms) | 1M first (ms) | 1M peak RSS (MiB) |
| --- | ---: | ---: | ---: | ---: |
| Rattle concat | 4.431 (4.279–4.642) | 49.455 (47.827–50.020) | 59.903 | 334.2 |
| Rattle GroupReport | 4.014 (3.784–4.342) | 41.303 (40.500–42.659) | 44.832 | 304.3 |
| pandas | 4.963 (4.396–5.250) | 32.994 (31.073–34.141) | 57.706 | 240.1 |
| Polars | 2.434 (2.333–2.706) | 22.468 (21.808–23.087) | 61.324 | 192.2 |

The keys are `i % 31` and `(i // 31) % 7`. Every thirteenth score
is null. All engines start with the input batches resident. The first
Rattle path concatenates batches before updating the report. The second
[updates a single report](../docs/reports.md) as each batch arrives.
pandas and Polars concatenate inside the timer and preserve first-seen
key order. The driver checks all 217 keys, sums and valid counts exactly,
and means to a relative tolerance of `1e-12`.

At 1M rows, avoiding concatenation cut Rattle's median by 8.15 ms
and peak RSS by 29.8 MiB. This test includes prepared input in memory.
See the [reader benchmarks](scan.md) for measurements of file-backed
inputs.

## Trim, lowercase and match a prefix

| Method | 100k repeat (ms) | 1M repeat (ms) | 1M first (ms) | 1M peak RSS (MiB) |
| --- | ---: | ---: | ---: | ---: |
| Rattle Utf8 | 4.035 (3.949–4.192) | 41.030 (40.671–41.479) | 49.415 | 370.1 |
| Rattle pre-encoded | 0.458 (0.436–0.541) | 4.463 (4.355–4.660) | 10.135 | 318.2 |
| pandas | 2.908 (2.711–3.335) | 24.543 (23.910–25.909) | 32.348 | 203.5 |
| Polars | 3.713 (3.505–4.178) | 32.967 (32.345–34.859) | 47.774 | 151.2 |

Eight distinct labels repeat in order, with a null at every thirteenth
position. The query trims both ends, lowercases each label, matches the
literal prefix `north`, then counts hits and sums their zero-based row
positions. The driver checks both totals. The 1M input has 461,537 hits.

Rattle's `Utf8`, pandas `string[pyarrow]` and Polars string columns
start with ordinary strings. Rattle's [categorical](../docs/text.md)
case starts with nullable codes. It evaluates the text operations on the
dictionary and looks up the results. Encoding contributes to peak memory
but is outside the timer. The 4.463 ms result applies to repeated use
of an existing dictionary.

## Reproduce

```sh
./run benchmark --queries --rows 100000 --batch 16384 --rounds 8 > /tmp/queries-100k.json
./run benchmark --queries --rows 1000000 --batch 16384 --rounds 8 > /tmp/queries-1m.json
```

[Measured revision 0d5ae38](https://github.com/alexvresearch/rattle-dataframe/tree/0d5ae38e2e6e95953d23440d798f229477bebebb)
includes the [Rattle executable source](queries.rt) and [Python driver](queries.py).
Each run rotates engine order and discards one warmup round. Both calls
in every pair are checked, including the warmup. The driver checks all
512 scores in order. Across the two sizes it validated 468 executions.
The raw files include first and repeat samples, peak memory, input
parameters and executable and driver digests.

The local environment was Linux x86-64 Docker under Rosetta on an
Apple M4 Pro with one logical CPU, Python 3.12.16, pandas 3.1.2,
Polars 2.2.0 and PyArrow 27.0.0. Translation, initialization and CPU
affinity affect the engines differently. Native multicore workloads can
give different results.
