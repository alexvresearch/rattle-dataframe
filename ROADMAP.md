# Rattle DataFrame roadmap

[User guide](docs/README.md) · [API reference](API.md) · [Benchmarks](benchmarks/README.md) · [Project history](docs/history.md)

## Available on main

Use named expressions to compute a rate, filter readings and take a mean by
station. For files larger than the working set, process each block as it
arrives and keep the running results. Dates and timestamps can be grouped
by day, week, month, quarter or year.

| Workflow | Available now |
| --- | --- |
| [Calculate with columns](docs/expressions.md) | Compare nullable values, cast numbers, check arithmetic and reduce a value column by a named key. |
| [Read incrementally](docs/reading.md) | Stop after a CSV block, Arrow IPC batch or Parquet row group. Project and prune Parquet groups before decoding. |
| [Work with calendar time](docs/dates.md) | Parse ISO input, normalize offsets to UTC and preserve compatible temporal types in Arrow and Parquet. |
| [Read fewer columns](docs/columnar.md#decode-only-the-requested-columns) | Choose Parquet columns in any order and skip irrelevant groups using a separate range column. |
| [Edit and clean batches](docs/columnar.md#clean-and-combine-batches) | Append rows, replace or rename columns, gather row positions, count nulls, build masks and fill gaps in either direction. |
| [Rank rows](API.md#ranking-and-frequency) | Select a stable top or bottom set, count keys, mark duplicates and assign ranks with or without gaps. |
| [Compare rows in groups](API.md#row-offsets-and-group-transforms) | Align lags, leads, differences and per-group results with the input. |
| [Measure variation](API.md#variance-and-correlation) | Compute variance, standard deviation, covariance and Pearson correlation on a table or by group. |

The [file and calendar benchmarks](benchmarks/scan.md) report peak memory, bytes read and elapsed time.
The [workflow benchmarks](benchmarks/workflows.md) compare stable top-100
selection and reading two of eight Parquet columns with pandas and Polars.

## Next

1. **Lazy file queries.** Connect named expressions to the readers. Push projections, integer range predicates and early limits into Parquet scans. Show the selected columns and candidate groups in a readable plan. Compare results and bytes read with the equivalent explicit visitor.
2. **Grouped reports across batches.** Support multiple keys and reductions in one pass. Carry sums and counts across batches so a mean gives every observation equal weight. Test interleaved keys, null groups, checked overflow and different batch boundaries.
3. **Text and category operations.** Start with nullable prefix and substring filters, trimming, case conversion and low-cardinality labels. Specify Unicode behavior and test dictionary changes across IPC batches.

These milestones describe the intended implementation order. Release dates depend on compatibility tests and measurements.

## Comparison with pandas and Polars

The table compares workflows with the [pandas DataFrame API](https://pandas.pydata.org/docs/reference/frame.html)
and [Polars DataFrame API](https://docs.pola.rs/api/python/stable/reference/dataframe/index.html).
The libraries use different data models. Rattle uses typed rows or named nullable
columns. A method with a similar name can have different ordering, type and error rules.

| Workflow | pandas | Polars | Rattle today | Remaining work |
| --- | --- | --- | --- | --- |
| Select and align | Label and position indexing | Expressions and selectors | [Typed projections](API.md#transformations) and [named expressions](docs/expressions.md) | Column selectors and explicit keyed alignment |
| Clean data | [Missing values](https://pandas.pydata.org/docs/user_guide/missing_data.html) and interpolation | [Null and NaN expressions](https://docs.pola.rs/user-guide/expressions/missing-data/) | [Null masks, row removal and directional fills](API.md#editing-batches-and-handling-nulls) | Interpolation and limited fills |
| Edit tables | Assign, rename and [concatenate](https://pandas.pydata.org/docs/user_guide/merging.html) | Add columns and [concatenate](https://docs.pola.rs/user-guide/transformations/concatenation/) | [Batch editing](API.md#editing-batches-and-handling-nulls) and [numeric casts](API.md#named-column-expressions) | Schema unions and text conversions |
| Rank and count | [Largest rows](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.nlargest.html), ranks and frequencies | [Top-k](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.top_k.html), ranks and frequencies | [Stable top-k, ranks and counts](API.md#ranking-and-frequency) | Percentile ranks and average tie ranks |
| Group and transform | [GroupBy](https://pandas.pydata.org/docs/user_guide/groupby.html) reductions and transforms | [Window expressions](https://docs.pola.rs/user-guide/expressions/window-functions/) | [Named group reductions](API.md#named-group-reductions) and [row-aligned transforms](API.md#row-offsets-and-group-transforms) | Grouped rolling windows and multiple named keys |
| Statistics | Variance, correlation and [windows](https://pandas.pydata.org/docs/user_guide/window.html) | Statistical expressions and rolling aggregates | [Summaries](API.md#numeric-summaries), [dispersion and Pearson correlation](API.md#variance-and-correlation) | Correlation matrices and exponential weighting |
| Join and reshape | Merge, pivot, melt and explode | Joins, pivots, unpivot and explode | [Lookup, many-to-many and as-of joins](API.md#joins), pivot and unpivot | Grouped as-of joins, list expansion and aggregation during pivot |
| Time series | [Datetime indexes and resampling](https://pandas.pydata.org/docs/user_guide/timeseries.html) | Temporal types and dynamic grouping | [Calendar grouping](docs/dates.md) and [fixed intervals](API.md#fixed-width-time-series) | Named zones, daylight-saving transitions and interval windows |
| Text and types | String, categorical and extension types | String, categorical, decimal and nested types | [Nine flat column types](API.md#typed-columns) and generic row types | Text kernels, categories, decimal, list and struct columns |
| File exchange | [CSV, Parquet, JSON, SQL and more](https://pandas.pydata.org/docs/user_guide/io.html) | [File and database readers](https://docs.pola.rs/user-guide/io/) | [CSV](API.md#csv), [Arrow IPC](API.md#arrow-ipc) and [projected Parquet reads](API.md#parquet) | Zstandard, JSON Lines and database adapters |
| Execution | Eager operations and chunked readers | [Lazy optimization](https://docs.pola.rs/user-guide/lazy/optimizations/) and [streaming](https://docs.pola.rs/user-guide/concepts/streaming/) | [Lazy row pipelines](API.md#lazy-execution) and [batch readers](docs/reading.md) | Lazy file plans, automatic predicate pushdown and bounded-memory joins |

## Longer term

- **Query planning.** Reuse common subexpressions across projections, filters and aggregations. Track peak memory for intermediate results.
- **Interoperability.** Add Zstandard, JSON Lines and nested data with independent round-trip fixtures. Keep unsupported logical types explicit.
- **Verification.** Extend [AnTT coverage](API.md#proofs) from rolling window alignment to the integer totals themselves. Add contracts for stable top-k selection and row-aligned grouping.
- **Scale.** Track peak memory and elapsed time on compact and sparse keys, wide files and large joins. Establish a single-thread baseline before evaluating parallel execution.
