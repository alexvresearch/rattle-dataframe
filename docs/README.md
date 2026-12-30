# DataFrames for Rattle documentation

[Project home](../README.md) · [API reference](../API.md) · [Examples](../examples/) · [Roadmap](../ROADMAP.md) · [Project history](history.md)

[Get started](getting-started.md) with a temperature summary or run
[two reports on public datasets](../examples/fieldwork/). For an existing
project, check the [compatibility policy](compatibility.md) and
[changelog](../CHANGELOG.md).

## User guide

| Task | Guide |
| --- | --- |
| Set up Docker or add a Bazel dependency | [Getting started](getting-started.md) |
| Read typed pages from a caller-owned database cursor (main) | [Database cursor example](../examples/database/README.md) |
| Read quoted records, parse numbers and write a CSV file | [Reading and writing CSV](csv.md) |
| Read, validate and write flat JSON objects | [JSON Lines](jsonl.md) |
| Choose columns by name or type and fill missing values | [Selectors and conditions](selectors.md) |
| Match nullable tables on one or more keys | [Named joins](named-joins.md) |
| Enrich batches with one lookup table | [Joins in file queries](file-joins.md) |
| Find the previous, next or nearest observation per key | [Grouped as-of joins](asof.md) |
| Keep fixed-width Arrow and Parquet columns packed during calculations | [Compact nullable columns](compact.md) |
| Run prepared SQL on a batch or a bounded collection of files (main) | [Optional Query adapter](../examples/query/README.md) |
| Combine reordered and missing fields across files | [Multi-file scans](files.md) |
| Calculate trailing means and resample irregular observations | [Time-based windows](time-windows.md) |
| Calculate lag, running totals and rolling means by key | [Grouped windows across batches](windows.md) |
| Find leads and forward maxima by sensor (main) | [Forward windows across batches](../API.md#forward-windows-across-batches) |
| Process a CSV block, Arrow batch or Parquet group at a time | [Reading in batches](reading.md) |
| Inspect a Parquet plan and limit a file query | [Lazy file queries](scans.md) |
| Filter and group in-memory batches in one call (main) | [Shipment totals](reports.md#group-in-memory-batches) |
| Group batches by multiple keys and calculate one report | [Grouped reports](reports.md) |
| Rank lap times within each heat (main) | [Competition and dense ranks](windows.md#rank-lap-times-within-each-heat) |
| Rank totals and break ties by customer (main) | [Breaking ties](reports.md#break-ties-with-another-column) |
| Sort invoice totals by customer (main) | [Ordering a report](reports.md#sort-the-finished-report) |
| Filter strings and encode repeated labels | [Text and categorical columns](text.md) |
| Calculate a rate, filter on it and average it by station | [Named column expressions](expressions.md) |
| Parse ISO dates and timestamps, then aggregate by month | [Dates and timestamps](dates.md) |
| Filter, rank, select the top rows or limit a lazy query | [Querying rows](queries.md) |
| Compute group transforms, variance, correlation and rolling statistics | [Grouping and time series](statistics.md) |
| Match keys, align timestamps or reshape a table | [Joining and reshaping tables](joins.md) |
| Clean and combine batches, convert files and read selected Parquet columns | [Arrow and Parquet](columnar.md) |
| Preserve cents, empty lists and missing fees across three formats (main) | [Move exact fees between formats](columnar.md#move-exact-fees-between-formats) |
| Read a contract and run the AnTT checker | [Formal verification](verification.md) |

## Choosing a table type

- **[`DataFrame<T>`](../API.md#rows)** owns rows of one type. Use tuples for small queries and structs for records with named fields. A query can change the row type.
- **[`LazyFrame`](../API.md#lazy-execution)** defers a sequence of row operations until you collect, count or fold the result. Use it to stop early or avoid intermediate tables.
- **[`RecordBatch`](../API.md#typed-columns)** stores nullable columns by name. Use it for typed file readers or when you learn the schema at runtime.
- **[`CompactBatch`](compact.md)** holds fixed-width columns with bitmaps. Use it for repeated access and arithmetic on nullable Arrow or Parquet data.
- **[`Scan`](scans.md)** runs expressions over file batches. Visit matches, collect batches or return one [grouped report](reports.md).
- **[`CsvTable`](../API.md#string-tables)** holds the header and string fields from a CSV document. Use [`parse_with`](../API.md#typed-rows) to build typed rows directly.

## Reference

The [API reference](../API.md) lists methods, input constraints, errors and ordering rules.
The [proof coverage table](../API.md#proofs) identifies the properties checked by AnTT.
The [benchmark report](../benches/README.md) includes raw measurements and reproduction commands.

For changes to the library, see [Contributing](../CONTRIBUTING.md).
