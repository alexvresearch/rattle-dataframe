# Rattle DataFrame roadmap

[User guide](docs/README.md) · [API reference](API.md) · [Benchmarks](benches/README.md) · [Project history](docs/history.md)

## On main after 0.5.0

- [Select Series rows](API.md#select-series-rows) by label or signed position. Repeated keys retain all matching rows in their original order. Label slices and Boolean masks remain open.

## In 0.5.0

[Pair a typed column with row labels](API.md#labeled-series) and preserve
duplicate labels when exporting a named series to an indexed batch.

[Look up and reverse arithmetic row labels](API.md#arithmetic-row-labels)
without storing a column of integers. Slices keep their signed step and
exclusive stop.

[Compare integer intervals](API.md#intervals) with four choices of endpoint
inclusion. Interval arrays accept missing pairs and validate all bounds.
[Interval indexes](API.md#look-up-interval-labels) return ordered positions
for points, exact labels and overlaps. [Cut](API.md#cut-values-into-bins)
assigns nullable codes from integer edges. Quantile cuts, inferred equal-width
bins, categorical labels and floating-point, datetime and duration bounds
remain open.

[Move exact fees between formats](docs/columnar.md#move-exact-fees-between-formats)
as decimal lists with two fractional digits. Compare the [supported list and record
layouts](API.md#lists-and-structs) before choosing a reader. For example,
two list levels work with integer, floating-point or text items in JSON
Lines and Arrow IPC. Parquet accepts Int64 items at that depth.

[Smooth a nullable measurement stream](API.md#exponentially-weighted-mean)
with one observation-based decay rate across batches.

[Compare named numeric columns](API.md#correlation-matrices) with a complete-pair
count for every Pearson coefficient.

[Group UTC events by local day or month](docs/dates.md#group-utc-events-by-local-day)
across Parquet files. The example covers both 23-hour and 25-hour days.

[Interpolate sensor readings](examples/interpolate.rt) only when
both observations fall within the chosen [span limit](API.md#linear-interpolation-by-group).
The endpoints can occur in [different batches](API.md#interpolate-across-batches).

[Fill one missed sample per sensor](examples/sensor_fill.rt) using
[limited fills by group](API.md#limited-fills-by-group). Forward
and backward fills retain each group's state across batches.

[Name a column's time zone](API.md#names-of-zones) and keep the name in
Arrow and Parquet files.

[Convert named zones](docs/dates.md#convert-a-named-zone) with an
optional Time Zones checkout. Keep UTC instants alongside local
readings through a repeated hour.

[Roll by local day or month](docs/time-windows.md#roll-by-local-day-or-month)
across batches. Count missing periods toward the width and keep both
readings from a repeated hour.

[Compare delivery times](examples/delivery_ranks.rt) with
[average and percentile ranks](API.md#ranking-and-frequency).
Equal times share the midpoint of their positions.

[Pivot a meter log](examples/named_pivot.rt) into one column per month.
[Named pivot](API.md#pivot-named-columns) rejects duplicate readings
and checks both width and cell limits before building the table.

The [monthly meter report](examples/unpivot.rt) uses
[bounded unpivot](API.md#unpivot-named-columns) to turn one named
column per month into one row per site and month.

[Reindex a sales table](examples/reindex.rt) by store and month.
Requested labels keep their order, missing combinations give nulls
and duplicate source labels raise an error.

The [meter report](examples/meter_totals.rt) combines batches whose
counters changed from 32 to 64 bits. [Batch concatenation](API.md#editing-batches-and-handling-nulls)
can widen integer or floating-point columns on request.

[Convert nullable text to dates or timestamps](API.md#convert-a-text-column)
and keep the original strings for review.

[Typed CSV row converters](API.md#missing-markers-in-typed-rows) can treat
`N/A` as a missing measurement and preserve it as a zone label in the
same record. Schema-driven batches and scans still use their defaults.

The [invoice example](examples/ordered.rt) filters rows, groups them and
[sorts the report](docs/reports.md#sort-the-finished-report) by one named
column. The [ranking example](examples/ranked.rt) orders the totals from
highest to lowest and breaks ties by customer name. The [lap times
example](examples/heats.rt) compares [competition, dense and average
ranks](API.md#group-ranks-within-a-batch) within each heat while
keeping the start list in order.

The [shipment example](examples/shipments.rt) uses
[`GroupReport::aggregate_batches`](docs/reports.md#group-in-memory-batches)
to filter and group two in-memory batches, then sort the totals. The
[optional Query adapter](examples/query/README.md) runs prepared SQL on a
record batch or a collection of files that fits a caller-supplied row budget.

The [ticket queue](examples/tickets.rt) sets [null placement per
key](API.md#sorting-a-batch) to put unscheduled tickets last and
unassigned priorities first within a deadline.

## Next

1. Apply SQL filters and projections during file scans before materializing a table.
2. Extend nested exchange beyond the [listed layouts](API.md#lists-and-structs). Records inside lists remain unsupported.

## New in 0.3

Every public function has a [proved contract](API.md#proofs) for what it
returns, and for when it fails.

## New in 0.2

The library is [plain Rattle](docs/verification.md) and every crate is
proved.

[Native Zstandard compression](docs/columnar.md#zstandard-compression)
works with Arrow IPC files and streams and both Parquet data page versions.
The [taxi example](examples/fieldwork/) reads the original files directly.

## Available in 0.1

The [station example](examples/stations.rt) combines CSV and JSON Lines,
calculates a five-minute mean across the file boundary and joins the
observations to a station directory.

| Workflow | Available now |
| --- | --- |
| [Join in a file query](docs/file-joins.md) | Probe one right index across batches with ordered duplicate matches and a global output ceiling. |
| [Align times by group](docs/asof.md) | Find the previous, next or nearest observation with an optional tolerance and check ordering across files. |
| [Keep nullable columns packed](docs/compact.md) | Read fixed-width Arrow IPC and Parquet columns, evaluate checked expressions and reuse storage. |
| [Join nullable tables](docs/named-joins.md) | Match one or more keys, expand duplicates or test membership. Borrow aligned columns in a read-only view or move them into the result. |
| [Read multiple files](docs/files.md) | Align fields by name, add typed nulls and carry filters, row limits and reports across sources. |
| [Analyze irregular observations](docs/time-windows.md) | Track trailing intervals per group and resample to an epoch grid with an optional offset. |
| [Select columns and values](docs/selectors.md) | Combine name and type selectors, test for missing values, fill from a second column or choose values with a Boolean condition. |
| [Track grouped windows](docs/windows.md) | Calculate lag, cumulative sums and rolling means within several keys across input batches. |
| [Read and write JSON Lines](docs/jsonl.md) | Stream flat objects with a declared schema, preserve nulls and locate invalid values by line and field. |
| [Query files](docs/scans.md) | Apply named expressions to CSV, JSON Lines, Arrow IPC and Parquet. Inspect column selection, integer bounds and candidate Parquet groups. Stop at a row limit. |
| [Group across batches](docs/reports.md) | Combine multiple keys, sums, valid counts, row counts, means, minima and maxima in one pass. |
| [Clean text and categories](docs/text.md) | Match literal prefixes, suffixes and substrings, trim and replace text, convert case and reconcile local dictionaries by label. |
| [Calculate with columns](docs/expressions.md) | Compare nullable values, cast numbers, check arithmetic and reduce a value column by a named key. |
| [Read incrementally](docs/reading.md) | Stop after a CSV block, Arrow IPC batch or Parquet row group. Project and prune Parquet groups before decoding. |
| [Work with calendar time](docs/dates.md) | Parse ISO input, normalize offsets to UTC and preserve compatible temporal types in Arrow and Parquet. |
| [Read fewer columns](docs/columnar.md#decode-only-the-requested-columns) | Choose Parquet columns in any order and skip irrelevant groups using a separate range column. |
| [Edit and clean batches](docs/columnar.md#clean-and-combine-batches) | Append rows, replace or rename columns, gather row positions, count nulls, build masks and fill gaps in either direction. |
| [Rank rows](API.md#ranking-and-frequency) | Select a stable top or bottom set, count keys, mark duplicates and assign competition, dense, average and percentile ranks. |
| [Compare rows in groups](API.md#row-offsets-and-group-transforms) | Align lags, leads, differences and per-group results with the input. |
| [Measure variation](API.md#variance-and-correlation) | Compute variance, standard deviation, covariance and Pearson correlation on a table or by group. |

The [file join and compact column benchmarks](benches/indices.md)
compare regular and irregular keys, timestamp ordering, complete reads
and conversion costs.
The [join and time series benchmarks](benches/series.md) vary key
distribution, file layout and sampling intervals.
The [pipeline benchmarks](benches/pipelines.md) compare column expressions,
grouped windows and JSON Lines, then vary group count, order and text length.
The [query benchmarks](benches/queries.md) compare a selective Parquet
scan, a two-key report and a string filter with pandas and Polars.
The [file and calendar benchmarks](benches/scan.md) report peak memory, bytes read and elapsed time.
The [workflow benchmarks](benches/workflows.md) compare stable top-100
selection and reading two of eight Parquet columns with pandas and Polars.

## Release priorities

The first priority is correctness on supported inputs.
Report an incorrect result with a minimal table, the query and the expected
output. The [compatibility policy](docs/compatibility.md) describes patch
releases and toolchain changes.

The [penguin example](examples/fieldwork/) handles a dataset-specific null marker in
application code. A CSV reader option should keep that policy local to
each field so a real label such as `N/A` survives in another column.

For performance, track elapsed time and retained allocations separately.
Measure copies of [aligned joins and nullable buffers](benches/indices.md)
alongside the borrowed and reusable paths. Check the same programs on
native x86-64 before generalizing from translated Docker measurements.

## Planned features

1. **Sort and rank named columns.** Measure sorting and grouped ranking on long runs, random keys and duplicate-heavy partitions.
2. **Aggregate duplicate pivot cells.** Offer explicit sum and count alongside strict duplicate rejection. Check overflow and distinguish empty groups from groups with only null values.
3. **Broader scan pruning.** Extend [paired comparisons on one integer column](docs/scans.md#inspect-a-parquet-query) to more predicates. Keep error order and check output parity and bytes read on selective and unselective files.

These features are candidates for a future minor release. Each needs a documented null policy, reference results and measurements on different input distributions.

## Comparison with pandas and Polars

The table compares workflows with the [pandas DataFrame API](https://pandas.pydata.org/docs/reference/frame.html)
and [Polars DataFrame API](https://docs.pola.rs/api/python/stable/reference/dataframe/index.html).
The libraries use different data models. Rattle uses typed rows or named nullable
columns. A method with a similar name can have different ordering, type and error rules.

| Workflow | pandas | Polars | Rattle today | Remaining work |
| --- | --- | --- | --- | --- |
| Select and align | Label and position indexing | Expressions and selectors | [Column selectors](docs/selectors.md), [named expressions](docs/expressions.md), [reindexing](API.md#reindex-by-named-keys), [outer, left, right and inner alignment with optional null matching](API.md#align-two-batches-on-both-axes) and [slicing by index level](API.md#slice-a-named-row-index) | Separate row and column modes and multi-level range slices |
| Clean data | [Missing values](https://pandas.pydata.org/docs/user_guide/missing_data.html) and interpolation | [Null and NaN expressions](https://docs.pola.rs/user-guide/expressions/missing-data/) | [Conditional fills](docs/selectors.md), [directional fills](API.md#editing-batches-and-handling-nulls), [limited grouped fills](API.md#limited-fills-by-group) and [linear interpolation](API.md#linear-interpolation-by-group) | Interpolation with wider coordinates |
| Edit tables | Assign, rename and [concatenate](https://pandas.pydata.org/docs/user_guide/merging.html) | Add columns and [concatenate](https://docs.pola.rs/user-guide/transformations/concatenation/) | [Batch editing](API.md#editing-batches-and-handling-nulls) and [schema unions](docs/files.md) | Numeric text conversions and promotion across numeric families |
| Rank and count | [Largest rows](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.nlargest.html), ranks and frequencies | [Top-k](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.top_k.html), ranks and frequencies | [Stable top-k, ranks and counts](API.md#ranking-and-frequency) | Grouped percentile ranks for named columns |
| Group and transform | [GroupBy](https://pandas.pydata.org/docs/user_guide/groupby.html) reductions and transforms | [Window expressions](https://docs.pola.rs/user-guide/expressions/window-functions/) | [Multi-key reports](docs/reports.md), [grouped windows](docs/windows.md) and [batch ranks](API.md#group-ranks-within-a-batch) (main) | Group ranks and forward-looking windows in scans |
| Statistics | Variance, correlation and [windows](https://pandas.pydata.org/docs/user_guide/window.html) | Statistical expressions and rolling aggregates | [Summaries](API.md#numeric-summaries), [dispersion and Pearson correlation](API.md#variance-and-correlation), [correlation matrices](API.md#correlation-matrices), [recursive mean](API.md#exponentially-weighted-mean) | Time-based decay and exponentially weighted variance |
| Join and reshape | [Merge](https://pandas.pydata.org/docs/reference/api/pandas.merge.html), pivot, melt and explode | [Joins](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.join.html), pivots, unpivot and explode | [Named joins](docs/named-joins.md), [file joins](docs/file-joins.md), [typed joins](API.md#joins), row pivots, [named pivot](API.md#pivot-named-columns) and [named unpivot](API.md#unpivot-named-columns) | Named column pivots with aggregation, outer joins in scans |
| Time series | [Datetime indexes and resampling](https://pandas.pydata.org/docs/user_guide/timeseries.html) | Temporal types and [dynamic grouping](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.group_by_dynamic.html) | [Grouped as-of joins](docs/asof.md), [local calendar grouping](docs/dates.md#group-utc-events-by-local-day), [named-zone conversion](docs/dates.md#convert-a-named-zone), [time windows and resampling](docs/time-windows.md), [local rolling windows](docs/time-windows.md#roll-by-local-day-or-month) | Calendar windows directly in file scans |
| Text and types | String, [categorical](https://pandas.pydata.org/docs/user_guide/categorical.html) and extension types | String, [categorical](https://docs.pola.rs/user-guide/expressions/categorical-data-and-enums/), decimal and nested types | [Nullable strings and categories](docs/text.md), [compact fixed-width types](docs/compact.md), [bounded regular expressions](examples/regex/README.md), [fixed-scale decimals](API.md#fixed-scale-decimals), [lists and structs by format](API.md#lists-and-structs) | Character classes, flat decimal fields and records inside lists |
| File exchange | [CSV, Parquet, JSON, SQL and more](https://pandas.pydata.org/docs/user_guide/io.html) | [File and database readers](https://docs.pola.rs/user-guide/io/) | [CSV](API.md#csv), [JSON Lines](docs/jsonl.md), [Arrow IPC](API.md#arrow-ipc), [projected Parquet reads](API.md#parquet) and [database cursor pages](examples/database/README.md) | Arbitrary nesting and live database drivers |
| Execution | Eager operations and chunked readers | [Lazy optimization](https://docs.pola.rs/user-guide/lazy/optimizations/) and [streaming](https://docs.pola.rs/user-guide/concepts/streaming/) | [Lazy row pipelines](API.md#lazy-execution) and [multi-file scans](docs/files.md) with [compound filters](docs/expressions.md#combine-conditions), [selective integer reads](docs/reading.md#read-integer-pairs-by-key) and [disk-backed join links](docs/budget-join.md) | General page skipping and joins where the right table exceeds memory |

## Longer term

- **Query planning.** Reuse common subexpressions across projections, filters and aggregations. Track peak memory for intermediate results.
- **Interoperability.** Check each additional nested layout against independent files in both directions. Include null parents, empty lists and malformed offsets.
- **Verification.** Extend [AnTT coverage](API.md#proofs) from rolling window alignment to the integer totals themselves. Add contracts for stable top-k selection, row-aligned grouping, column expressions, named joins and file round trips.
- **Scale.** Track peak memory and elapsed time on compact and sparse keys, wide files and large joins. Repeat the [serial and parallel invoice comparison](examples/parallel/README.md#invoice-independent-orders) on native x86-64.
