# Performance follow-up

[All benchmarks](README.md) · [Joins and time windows](series.md) · [Slower medians against pandas](pandas.md)

The tables show median repeat time in milliseconds on one Linux Docker
CPU under Rosetta. Each peer time comes from the same run as the Rattle
time beside it. **†** marks Rattle times higher than pandas. Earlier
measurements come from separate runs on the same fixtures. They show
the scale of the change without isolating the effect of each edit.

## Reports, text and projection

| One million rows | Earlier Rattle | Rattle | pandas | Polars |
| --- | ---: | ---: | ---: | ---: |
| [Two keys, 217 groups](queries-series-1m.json) | [38.313 †](queries-recheck-1m.json) | 19.063 | 29.155 | 21.366 |
| [Named monthly report](scan-recheck-1m.json) | [43.741 †](scan-1m.json) | 24.869 | 27.281 | 21.925 |
| [Trim, lowercase, prefix](queries-series-1m.json) | [26.832 †](queries-before-text-1m.json) | 10.450 | 23.374 | 32.160 |
| [Read two of eight Parquet columns](workflows-recheck-1m.json) | [4.205 †](workflows-1m.json) | 1.153 | 3.299 | 1.977 |

Earlier two-key, monthly and projection times also exceeded their
contemporary pandas medians. The [historical index](pandas.md) includes
the peer values and range overlap for each run.

- **Reports.** Nearby integer and dictionary keys use a bounded lookup
  table of up to 128 KiB per index on x86-64. Sparse keys fall back to
  hashing. The report reuses a preceding total for means and counts of
  the same input. The 1M run measured 25.409 ms when concatenating
  batches before grouping and 19.063 ms for a single incremental report.
- **Monthly totals.** Paired casts from integer columns to `Float64` can
  run in the arithmetic loop. Dates in the current calendar interval
  reuse its boundaries. Consecutive equal keys share one map lookup.
- **Text.** A case conversion followed by a prefix or suffix check can
  examine an ASCII edge directly. Non-ASCII edges still use Unicode
  conversion. The [100,000-row rerun](queries-series-100k.json) measured
  1.044 ms against 2.567 ms for pandas. At one million rows, pre-encoded
  categories took 1.844 ms, excluding dictionary construction.
- **Parquet.** Dense fixed-width pages can skip per-row level storage
  and check widths once. The [projection workload](workflows.md) starts
  from in-memory bytes and materializes two columns. The old full-read
  control took **25.150 †** ms.

## Read two columns and sum one

[One million rows](scan-recheck-1m.json), 16,384 rows per batch.
Every row contributes to the answer. Visitors release each decoded
batch. Collectors retain all output batches, like the peer tables.
The byte-slice path also reads the complete file into memory first.

| Format | Rattle byte slice | Rattle collected batches | Rattle visitor | pandas | Polars |
| --- | ---: | ---: | ---: | ---: | ---: |
| Arrow IPC stream | **9.774 †** | **9.646 †** | 4.109 | 5.459 | 3.968 |
| Parquet | 10.487 | 10.165 | 4.812 | 10.520 | 9.923 |

The general Arrow reader expands two million values into `Option<i64>`,
about 30.5 MiB here. Keeping the input adds another 15.3 MiB. Buffer
reuse reduces temporary work, but retaining the expanded output still
costs more than the pandas read. The
[compact integer reader](../API.md#compact-arrow-integer-streams) retains
the encoded values and validity maps. It took **5.129 ms**, with a range
of 4.502–5.371 ms against 5.000–5.816 ms for pandas. It supports signed
integer streams only. Its process peak was 273.1 MiB, compared with
289.1 MiB for general collection and 188.9 MiB for pandas.

The whole Parquet read and pandas ranges also overlap. The full input
timer now forwards bulk reads to the underlying file while counting
bytes. Earlier byte-slice timings used the counting wrapper's default
read loop. These are different I/O paths.

A [selective Parquet query](queries-series-1m.json) returned 512 scores.
Reading every column before filtering took **44.476 †** ms. The planned
scan read 302,081 of 48,068,403 bytes and took 0.401 ms. pandas took
5.186 ms and Polars took 3.459 ms. The full-read control deliberately
does more physical work.

## Other measured tradeoffs

The [ordered generic sum](../API.md#checked-group-sums) supports keys
with an ordering and reports the input key at the first overflowing
addition. The [632,406-key run](million.json) measured **88.853 †** ms
against 50.060 ms for pandas. The integer-specific `group_sum_i64`
took 37.279 ms on the same keys. These are historical measurements.
The generic method retains its existing AnTT contract.

The [half-selective filter](transforms.json) measured **3.504 †** ms
eager and **3.330 †** ms lazy against 3.038 ms for pandas.
`filter_select` batches matching positions before projection and took
1.449 ms. Its callbacks can run in a different order from a lazy query
that stops at a limit.

## Reproduce

```sh
./run benchmark --queries --rows 100000 --batch 16384 --rounds 5
./run benchmark --queries --rows 1000000 --batch 16384 --rounds 5
./run benchmark --scan --rows 1000000 --batch 16384 --rounds 5
./run benchmark --workflows --rows 1000000 --rounds 8
python3 benchmarks/audit.py
python3 benchmarks/audit.py --metric first
python3 benchmarks/audit.py --metric rss
```

The [query](queries.md), [file](scan.md) and [workflow](workflows.md)
reports describe each input. The JSON files preserve raw samples,
versions, hashes and the measured Git revisions. The audit recomputes
medians from those samples and checks recorded comparison flags.
