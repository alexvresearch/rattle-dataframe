# Joins, multi-file Parquet and time windows

[All benchmarks](README.md) · [200,000 rows](series-200k.json) · [1,000,000 rows](series-1m.json) · [Projection rerun](series-projection-1m.json) · [Reproduce](#reproduce)

At one million rows, a grouped trailing mean took **23.13 ms** across
batches and **26.04 ms** on one Rattle table. pandas took 112.92 ms
and Polars took 25.61 ms on one table. For a sorted one-to-one join,
whether the caller could give up both inputs mattered more than the
lookup algorithm.

Tables show median repeat times in milliseconds on one Linux x86-64
Docker CPU under Rosetta. Lower is faster. **†** marks every Rattle
median above pandas in the same run. See the [complete comparison
index](pandas.md) for earlier revisions and baseline implementations.

## Named joins

Both tables contain the stated number of rows. [Borrowing](../docs/named-joins.md)
leaves them intact. Consuming them can transfer columns directly to the
result. Both timed calls include validation of keys, indexing and result
construction. Each engine produces the same ordered rows.

| Rows per side | Keys | Borrowed | Consumed | pandas | Polars |
| ---: | --- | ---: | ---: | ---: | ---: |
| 200,000 | Sorted unique | 0.496 | 0.276 | 1.352 | 5.394 |
| 200,000 | Sparse, shuffled | 3.753 | 3.365 | 9.098 | 6.770 |
| 200,000 | Hot key | 4.075 | 3.889 | 10.914 | 8.162 |
| 200,000 | Two nullable columns | 3.100 | 2.784 | 12.859 | 14.442 |
| 1,000,000 | Sorted unique | **10.012 †** | 1.360 | 2.858 | 80.053 |
| 1,000,000 | Sparse, shuffled | 52.421 | 46.981 | 55.139 | 78.831 |
| 1,000,000 | Hot key | 14.132 | 15.936 | 42.206 | 81.937 |
| 1,000,000 | Two nullable columns | 26.413 | 18.161 | 49.480 | 136.774 |

- **Sorted unique.** The inner join checks equality and strict order before
  skipping the index. Borrowing still copies three nullable `Int64` columns,
  about 46 MiB at one million rows. The [earlier implementation](series-borrowed-1m.json)
  took 14.735 ms and used a peak of 387.5 MiB. With the shortcut, process
  peaks were 364.5 MiB borrowed, 318.7 MiB consumed and 178.4 MiB for pandas.
- **Sparse.** A left join probes shuffled signed 40-bit keys. Every fourth
  left key misses. The sparse index hashes the key instead of allocating
  a slot for each possible integer.
- **Hot key.** Every eighth left row matches four right rows. Other left
  rows match once. A million input rows produce 1,375,000 pairs, so the
  result needs new columns even when it consumes both inputs.
- **Nullable pair.** A left join matches two integers against reversed keys.
  Each component can be null. pandas drops incomplete right keys inside
  its timer to implement the same null policy. Direct indexing uses an
  independently checked digit per column when the combined range needs
  at most twice as many slots as right rows. Sparse pairs use typed hash
  keys. At 200,000 rows this change took the borrowed median from
  [21.951](series-initial-200k.json) to [2.709 ms](series-pairs-200k.json).
  The subsequent run with both Rattle methods above measured 3.100 ms.

## Aligned file reads

[Scan multiple files](../docs/files.md) against an explicit schema and
retain the two projected columns. Files change column order. One file
in four omits `score`. Other files have a null score every 29 rows.
The wide schema has twelve extra fields, the narrow one has one.
Each run includes opening all files and materializing the results.

| Rows | Layout | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 200,000 | 4 narrow files | 1.143 | 3.125 | 2.950 |
| 200,000 | 32 narrow files | 1.562 | 5.553 | 5.277 |
| 200,000 | 4 wide files | 1.182 | 3.404 | 2.964 |
| 1,000,000 | 4 narrow files | 9.560 | 10.754 | 9.116 |
| 1,000,000 | 32 narrow files | 8.889 | 11.300 | 10.659 |
| 1,000,000 | 4 wide files | 9.938 | 10.476 | 9.065 |

The [initial million-row run](series-1m.json) recorded **9.013 †** against
8.991 ms for pandas on four narrow files. Rattle cloned projected columns
after decoding. `into_project` now moves them. A [buffer identity
test](../tests/files.rt) covers reordering and repeated projections.
The last three rows are the [full rerun of these layouts](series-projection-1m.json).
Absolute times changed in both directions. The data does not establish
a consistent speedup from the move. Polars led both four-file reruns.

Fixtures use uncompressed PLAIN Parquet V1 with row groups of at most
16,384 rows. pandas uses PyArrow with an explicit schema and Arrow-backed
columns. The recorded projected chunk sizes come from footers. Physical
read counts are unavailable in this comparison.

## Time-based windows

[Trailing means](../docs/time-windows.md) cover the last 1,024 ms,
excluding the lower endpoint, for 32 interleaved sites. Regular inputs
advance one millisecond per row. Bursty inputs introduce 59 ms and
2,048 ms gaps. Resampling totals readings in occupied 512 ms intervals
with 80% of the input at a single site. It includes pre-epoch timestamps.

| Rows | Calculation | Rattle batches | Rattle table | pandas | Polars |
| ---: | --- | ---: | ---: | ---: | ---: |
| 200,000 | Regular mean | 4.913 | 4.871 | 22.381 | 5.881 |
| 200,000 | Bursty mean | 4.836 | 4.845 | 22.269 | 5.858 |
| 200,000 | Resampled sum | 4.656 | 4.532 | 7.646 | 4.829 |
| 1,000,000 | Regular mean | 23.127 | 26.043 | 112.922 | 25.610 |
| 1,000,000 | Bursty mean | 24.423 | 27.109 | 114.999 | 26.570 |
| 1,000,000 | Resampled sum | 21.591 | 21.706 | 26.920 | 23.342 |

The table columns use one input for each engine. The Rattle batch
variant consumes 16,384 rows at a time and releases each rolling result
after validation. Both resampling variants keep all occupied bins until
the final output. pandas restores original row order for grouped means.
Polars led both full-table rolling means at one million rows.

For the regular million-row mean, median peak process memory was
259.4 MiB for Rattle batches, 319.1 MiB for one Rattle table, 298.8 MiB
for pandas and 181.5 MiB for Polars. These Linux high-water marks include
the runtime, input preparation and first-call validation.

## Reproduce

```sh
./run benchmark --series --rows 200000 --batch 16384 --rounds 5
./run benchmark --series --rows 1000000 --batch 16384 --rounds 5
./run benchmark --series --rows 1000000 --batch 16384 --rounds 5 \
  --cases aligned_few aligned_many aligned_wide
```

The [driver](series.py) pins one CPU and limits worker pools to one.
The host was an Apple M4 Pro. Docker ran Linux amd64 using Rosetta,
Python 3.12.16, pandas 3.1.2, Polars 2.2.0 and PyArrow 27.0.0. Rattle
used `-O3`. Translation and process memory differ from native execution.
These measurements do not predict multicore throughput.

After one warmup round, five measured rounds rotate engine order.
A fresh process runs each query twice. The first and repeat calls use
the same data distribution. The tables use the second call. Generation,
imports, validation and output transfer are outside the timer. The raw
files include both calls, process memory, input hashes for Parquet,
revision, binary hash, ranges and environment.

Both scales check 444 query results each, including warmups. The file
rerun checks another 108. Independent oracles check all join and file
rows, including order and nulls. Time queries compare row counts,
position-weighted sums and ordered digests. Means are rounded to
1/65,536 before comparison. For earlier workloads see the
[performance follow-up](rechecks.md).
