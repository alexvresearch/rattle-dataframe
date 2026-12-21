# Rattle DataFrame roadmap

[User guide](docs/README.md) · [API reference](API.md) · [Benchmarks](benchmarks/README.md) · [Project history](docs/history.md)

## Available on main

The [station example](examples/stations.rt) combines CSV and JSON Lines,
calculates a five-minute mean across the file boundary and joins the
observations to a station directory.

| Workflow | Available now |
| --- | --- |
| [Join nullable tables](docs/named-joins.md) | Match one or more keys, expand duplicates or test membership. Reuse aligned columns when consuming both inputs. |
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
| [Rank rows](API.md#ranking-and-frequency) | Select a stable top or bottom set, count keys, mark duplicates and assign ranks with or without gaps. |
| [Compare rows in groups](API.md#row-offsets-and-group-transforms) | Align lags, leads, differences and per-group results with the input. |
| [Measure variation](API.md#variance-and-correlation) | Compute variance, standard deviation, covariance and Pearson correlation on a table or by group. |

The [join and time series benchmarks](benchmarks/series.md) vary key
distribution, file layout and sampling intervals.
The [pipeline benchmarks](benchmarks/pipelines.md) compare column expressions,
grouped windows and JSON Lines, then vary group count, order and text length.
The [query benchmarks](benchmarks/queries.md) compare a selective Parquet
scan, a two-key report and a string filter with pandas and Polars.
The [file and calendar benchmarks](benchmarks/scan.md) report peak memory, bytes read and elapsed time.
The [workflow benchmarks](benchmarks/workflows.md) compare stable top-100
selection and reading two of eight Parquet columns with pandas and Polars.

## Next

1. **Joins in file queries.** Build a reusable index for a dimension table, probe it across source batches and enforce a single result limit. Test duplicate keys across files and report peak memory as the build side grows.
2. **Grouped as-of joins.** Match the previous, next or nearest timestamp within each key. Specify tolerance, ties and null behavior, then compare sorted and interleaved groups.
3. **Compact nullable columns.** Extend the [Arrow integer reader](API.md#compact-arrow-integer-streams) to more types and share packed buffers with Parquet and expressions. Measure complete table reads, random access, conversions and memory alongside streaming scans.

These milestones describe the intended implementation order. Release dates depend on compatibility tests and measurements.

## Comparison with pandas and Polars

The table compares workflows with the [pandas DataFrame API](https://pandas.pydata.org/docs/reference/frame.html)
and [Polars DataFrame API](https://docs.pola.rs/api/python/stable/reference/dataframe/index.html).
The libraries use different data models. Rattle uses typed rows or named nullable
columns. A method with a similar name can have different ordering, type and error rules.

| Workflow | pandas | Polars | Rattle today | Remaining work |
| --- | --- | --- | --- | --- |
| Select and align | Label and position indexing | Expressions and selectors | [Column selectors](docs/selectors.md) and [named expressions](docs/expressions.md) | Explicit keyed alignment and index labels |
| Clean data | [Missing values](https://pandas.pydata.org/docs/user_guide/missing_data.html) and interpolation | [Null and NaN expressions](https://docs.pola.rs/user-guide/expressions/missing-data/) | [Conditional fills](docs/selectors.md) and [directional fills](API.md#editing-batches-and-handling-nulls) | Interpolation and limited fills |
| Edit tables | Assign, rename and [concatenate](https://pandas.pydata.org/docs/user_guide/merging.html) | Add columns and [concatenate](https://docs.pola.rs/user-guide/transformations/concatenation/) | [Batch editing](API.md#editing-batches-and-handling-nulls) and [schema unions](docs/files.md) | Text conversions and automatic type promotion |
| Rank and count | [Largest rows](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.nlargest.html), ranks and frequencies | [Top-k](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.top_k.html), ranks and frequencies | [Stable top-k, ranks and counts](API.md#ranking-and-frequency) | Percentile ranks and average tie ranks |
| Group and transform | [GroupBy](https://pandas.pydata.org/docs/user_guide/groupby.html) reductions and transforms | [Window expressions](https://docs.pola.rs/user-guide/expressions/window-functions/) | [Multi-key reports](docs/reports.md) and [grouped windows](docs/windows.md) | Group ranks and forward-looking windows in scans |
| Statistics | Variance, correlation and [windows](https://pandas.pydata.org/docs/user_guide/window.html) | Statistical expressions and rolling aggregates | [Summaries](API.md#numeric-summaries), [dispersion and Pearson correlation](API.md#variance-and-correlation) | Correlation matrices and exponential weighting |
| Join and reshape | [Merge](https://pandas.pydata.org/docs/reference/api/pandas.merge.html), pivot, melt and explode | [Joins](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.join.html), pivots, unpivot and explode | [Named joins](docs/named-joins.md), [typed joins](API.md#joins), pivot and unpivot | Grouped as-of joins and aggregation during pivot |
| Time series | [Datetime indexes and resampling](https://pandas.pydata.org/docs/user_guide/timeseries.html) | Temporal types and [dynamic grouping](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.group_by_dynamic.html) | [Calendar grouping](docs/dates.md), [time windows and resampling](docs/time-windows.md) | Named zones, daylight-saving transitions and calendar-aware windows |
| Text and types | String, [categorical](https://pandas.pydata.org/docs/user_guide/categorical.html) and extension types | String, [categorical](https://docs.pola.rs/user-guide/expressions/categorical-data-and-enums/), decimal and nested types | [Nullable strings and categories](docs/text.md), [numeric and temporal types](API.md#typed-columns) | Regular expressions, decimal, list and struct columns |
| File exchange | [CSV, Parquet, JSON, SQL and more](https://pandas.pydata.org/docs/user_guide/io.html) | [File and database readers](https://docs.pola.rs/user-guide/io/) | [CSV](API.md#csv), [JSON Lines](docs/jsonl.md), [Arrow IPC](API.md#arrow-ipc) and [projected Parquet reads](API.md#parquet) | Zstandard, nested JSON and database adapters |
| Execution | Eager operations and chunked readers | [Lazy optimization](https://docs.pola.rs/user-guide/lazy/optimizations/) and [streaming](https://docs.pola.rs/user-guide/concepts/streaming/) | [Lazy row pipelines](API.md#lazy-execution) and [multi-file scans](docs/files.md) with Parquet projection and integer pruning | Compound predicates, page-level skipping and bounded-memory joins |

## Longer term

- **Query planning.** Reuse common subexpressions across projections, filters and aggregations. Track peak memory for intermediate results.
- **Interoperability.** Add Zstandard and nested data with independent round-trip fixtures. Keep unsupported logical types explicit.
- **Verification.** Extend [AnTT coverage](API.md#proofs) from rolling window alignment to the integer totals themselves. Add contracts for stable top-k selection and row-aligned grouping.
- **Scale.** Track peak memory and elapsed time on compact and sparse keys, wide files and large joins. Establish a single-thread baseline before evaluating parallel execution.
