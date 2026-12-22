# File reads and monthly reports

[Benchmarks](README.md) · [Batch readers](../docs/reading.md) · [Expressions](../docs/expressions.md) · [Reproduce locally](#reproduce-locally)

At one million rows, processing one batch at a time saved **36–56 MiB**
of peak process memory compared with reading the entire file in Rattle.
The Arrow and Parquet visitors also finished faster. CSV times overlapped.
For a monthly report on data already in memory, typed Rattle rows were
the fastest option measured. Named expressions took more time than both
pandas and Polars at that size.

All times are **median milliseconds (minimum–maximum)** across eight rounds
on one logical CPU. The main tables show the second call in each process.
[First calls](#first-call-cost) include initialization that may matter for
short-lived commands.

[Measured revision](https://github.com/alexvresearch/rattle-dataframe/tree/35b3eeca9417900ed715ebaac635678f0d182116)
· [100,000 rows](scan-100k.json) · [1,000,000 rows](scan-1m.json)

## Read both columns and sum the scores

| File | Rows | Whole file | Visitor | pandas | Polars |
| --- | --- | --- | --- | --- | --- |
| CSV | 100,000 | 2.28 (2.24–2.47) | 2.35 (2.19–2.43) | 5.58 (5.12–6.05) | 4.43 (4.22–5.07) |
| CSV | 1,000,000 | 23.46 (22.89–25.93) | 24.34 (23.52–24.82) | 37.04 (36.27–41.07) | 29.42 (28.32–33.10) |
| Arrow stream | 100,000 | 0.51 (0.46–0.60) | 0.46 (0.39–0.54) | 1.29 (1.21–1.43) | 0.72 (0.58–0.95) |
| Arrow stream | 1,000,000 | 8.93 (8.56–9.38) | 4.62 (4.50–4.69) | 4.95 (4.65–5.19) | 2.92 (2.68–3.34) |
| Parquet | 100,000 | 0.84 (0.80–1.04) | 0.72 (0.62–0.76) | 2.71 (2.20–3.29) | 2.17 (1.81–2.64) |
| Parquet | 1,000,000 | 11.98 (11.43–15.12) | 7.01 (6.73–7.34) | 9.36 (7.75–10.61) | 7.56 (7.11–9.16) |

The CSV visitor finished ahead of both Python libraries on these unquoted
integer inputs. Polars read the million-row Arrow stream faster. Parquet
ranges for Polars and the Rattle visitor overlap at one million rows.

## Filter rates and sum by month

| Rows | Rattle rows | Rattle expressions | pandas | Polars |
| --- | --- | --- | --- | --- |
| 100,000 | 1.73 (1.66–1.89) | 3.18 (3.11–3.40) | 4.96 (4.48–5.58) | 3.89 (3.53–9.06) |
| 1,000,000 | 18.19 (17.72–19.01) | 43.74 (41.39–46.74) | 30.09 (29.03–31.67) | 23.63 (22.19–28.89) |

All four implementations returned the same 49 monthly totals. The typed
row pipeline projects just the day and rate. The expression pipeline
materializes two numeric casts and the rate, then filters all four columns.
Its peak RSS at one million rows was 368.5 MiB, against 330.3 MiB for
typed rows.

## Peak memory

Median Linux process high-water marks in MiB. Each Rattle pair uses the
same executable and the same 16,384-row batch size at both scales.
Savings are differences of unrounded medians.

| File | Whole file 100k | Whole file 1M | Visitor 100k | Visitor 1M | Saved at 1M |
| --- | --- | --- | --- | --- | --- |
| CSV | 260.9 | 294.0 | 258.3 | 258.3 | 35.7 |
| Arrow stream | 263.1 | 314.6 | 258.8 | 258.7 | 55.8 |
| Parquet | 263.2 | 314.8 | 259.0 | 259.2 | 55.6 |

### Across engines at one million rows

| Workload | Rattle | pandas | Polars |
| --- | --- | --- | --- |
| CSV | 258.3 | 177.5 | 105.5 |
| Arrow stream | 258.7 | 188.6 | 82.6 |
| Parquet | 259.2 | 207.3 | 102.1 |
| Monthly report | 368.5 | 209.3 | 132.2 |

Rattle uses the visitor for file reads and named expressions for the report.
The driver samples `VmHWM` after the first result and before the second
call. These totals include runtime startup, imports, input construction and
result reporting. Rattle has the highest absolute peak here. Its file
visitor peak changed by less than 1 MiB when input grew tenfold.
The separate [reader limits](../API.md#bounded-reads) describe how large a
record, dictionary, batch or group can be.

## Stop after one block

These queries return the sum of the **first 16,384 rows** of each million-row
input. Full scans above return the sum of all rows. The counter records bytes
delivered by `Read`, including CSV read-ahead and Parquet footer access.
The OS may satisfy requests from cache. Both complete Rattle paths read
exactly the file length on these fixtures.

| File | Full bytes | First block bytes | Read share | First block ms |
| --- | --- | --- | --- | --- |
| CSV | 10,791,775 | 155,648 | 1.44% | 0.38 (0.33–0.41) |
| Arrow stream | 16,012,096 | 262,520 | 1.64% | 0.11 (0.10–0.13) |
| Parquet | 16,023,709 | 276,467 | 1.73% | 0.22 (0.21–0.26) |

## First call cost

First invocation on a million rows, measured in the same processes as the
repeat calls. Rattle again uses visitors and named expressions.

| Workload | Rattle | pandas | Polars |
| --- | --- | --- | --- |
| CSV | 26.80 (25.94–27.35) | 65.45 (63.36–79.96) | 103.23 (100.91–120.17) |
| Arrow stream | 7.34 (7.11–7.56) | 34.30 (33.73–39.03) | 12.23 (11.88–13.99) |
| Parquet | 11.85 (11.69–13.16) | 107.73 (103.44–110.21) | 90.99 (86.80–92.57) |
| Monthly report | 51.02 (47.70–54.31) | 54.17 (50.47–61.70) | 117.92 (109.08–122.52) |

## Changes during development

The [initial run](scan-before-1m.json) at
[7400c8f](https://github.com/alexvresearch/rattle-dataframe/tree/7400c8f257dc9b402c54287591a4257c8699b127)
used the same fixtures and driver. The CSV visitor now reuses one field
buffer across complete unquoted records. Quoted and split records still
follow the record decoder.

| Operation | Initial version | Current version |
| --- | --- | --- |
| CSV visitor | 52.03 (50.67–53.80) | 24.34 (23.52–24.82) |
| Whole CSV file | 20.22 (19.82–20.65) | 23.46 (22.89–25.93) |
| Monthly report | 43.78 (42.29–46.38) | 43.74 (41.39–46.74) |

The visitor median fell by 53%. The whole-file CSV median rose by 16%
across builds even though its parser source stayed the same. The cause of
that difference is unresolved. Reserving the exact filtered row count cut
the monthly expression peak from 385.2 to 368.5 MiB. Its timing ranges overlap.

## Reproduce locally

```sh
./run benchmark --scan --rows 100000 --batch 16384 --rounds 8 > small.json
./run benchmark --scan --rows 1000000 --batch 16384 --rounds 8 > large.json
```

The [driver](scan.py) pins each child to one logical CPU and limits the
worker pools. It rotates the order of the engines, discards a warmup round,
then runs eight measured rounds. Each engine starts in a fresh process per
round and runs the query twice. The first call includes any library setup
after imports. The second measures a repeat in the same process. Startup,
input generation, imports, result validation and output are outside the timer.

The [Rattle executable](scan.rt) uses `-O3`. All engines ran locally with
Linux x86-64 Docker under Rosetta on an Apple M4 Pro, Python 3.12.16,
pandas 3.1.2, Polars 2.2.0 and PyArrow 27.0.0. Translation and single-CPU
affinity affect these results. Native and multicore timings may differ.

### File workload

Each file contains two non-null Int64 columns. For zero-based row `i`,
`id = i + 1` and `score = (17 * i) % 1009 + 1`. The inputs are unquoted
CSV, an uncompressed Arrow IPC stream and plain uncompressed Parquet V1.
Each group or block holds up to 16,384 rows.

Timing includes opening the file, decoding both columns, counting the rows
and summing `score`. Inputs are in the filesystem cache. The Rattle whole-file
path reads all bytes and materializes all rows or batches. The visitor
retains a running count and sum. pandas and Polars read the full table.
pandas uses PyArrow for IPC and Parquet. Counts and sums are checked against
the input formula for every call, including warmups.

### Monthly workload

The in-memory table has a date and two Int64 columns. The epoch day is
`(i % 1461) - 730`. The score follows the file workload and the duration
cycles through 1, 2 and 4 hours. Compute score per hour as Float64, keep
rates at least 100, group by calendar month and sum those rates.
The row version uses typed functions and the column version uses
[named expressions](../docs/expressions.md). Both use the same calendar logic.
pandas groups by monthly periods and Polars collects a lazy query.
The driver verifies every month and total against an independent Gregorian
calendar calculation. Quarter units are exact for these inputs.
