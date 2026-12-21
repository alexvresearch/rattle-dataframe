# Rattle DataFrame roadmap

[User guide](docs/README.md) · [API reference](API.md) · [Benchmarks](benchmarks/README.md) · [Project history](docs/history.md)

The first priority is a complete trip from a Parquet file to a report.
Read the required columns, clean missing data, compare each observation
with its group and rank the results. Preserve row order, numeric widths
and nulls throughout.

## In development

| Work | Completion criteria |
| --- | --- |
| Parquet projection | Request columns in any order and skip unneeded pages. Allow a range predicate on a column absent from the output. |
| Batch editing | Combine row groups, add or replace a column, rename a field and gather rows. Reject incompatible schemas and invalid indices. |
| Missing values | Build null masks, drop incomplete rows and fill gaps in both directions. Preserve the distinction between a null and NaN. |
| Top rows and frequency | Select the largest or smallest rows with stable ties. Count distinct keys, mark duplicates and assign ranks in input order. |
| Group transforms | Broadcast a reduction to every row of its group. Compute lags, leads and differences without moving rows between groups. |
| Dispersion | Compute variance, standard deviation, covariance and Pearson correlation for a table or group. Specify the divisor and undefined cases. |

## Next

1. **Named column operations.** Start with nullable comparisons, checked arithmetic and numeric casts. Use the resulting columns in masks and group reductions. A report should be able to compute a rate, filter on that rate and aggregate by station without copying the data into row tuples. Cover division by zero, overflow and mismatched lengths.
2. **Bounded file reads.** Process one Parquet row group, Arrow batch or CSV block at a time. Allow a caller to stop early. Measure peak memory and bytes read separately from elapsed time. A reader that takes the entire file as a byte slice still needs that input in memory.
3. **Dates and timestamps.** Preserve date and timestamp types and units through Arrow and Parquet. Parse ISO dates and group by calendar intervals. Test leap days, dates before 1970 and time zone offsets before accepting those annotations.

These milestones describe the intended implementation order. Release dates depend on compatibility tests and measurements.

## Comparison with pandas and Polars

The table compares workflows with the [pandas DataFrame API](https://pandas.pydata.org/docs/reference/frame.html)
and [Polars DataFrame API](https://docs.pola.rs/api/python/stable/reference/dataframe/index.html).
The libraries use different data models. Rattle uses typed rows or named nullable
columns. A method with a similar name can have different ordering, type and error rules.

| Workflow | pandas | Polars | Rattle today | Remaining work |
| --- | --- | --- | --- | --- |
| Select and align | Label and position indexing | Expressions and selectors | [Typed projections and masks](API.md#transformations) | Named expressions, column selectors and explicit keyed alignment |
| Clean data | [Missing values](https://pandas.pydata.org/docs/user_guide/missing_data.html) and interpolation | [Null and NaN expressions](https://docs.pola.rs/user-guide/expressions/missing-data/) | Optional rows and nullable columns | Directional fill, interpolation and limited fills |
| Edit tables | Assign, rename and [concatenate](https://pandas.pydata.org/docs/user_guide/merging.html) | Add columns and [concatenate](https://docs.pola.rs/user-guide/transformations/concatenation/) | Row concatenation and batch projection | Batch editing, schema unions and typed casts |
| Rank and count | [Largest rows](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.nlargest.html), ranks and frequencies | [Top-k](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.top_k.html), ranks and frequencies | Stable sorting and first-key deduplication | Stable top-k, ranks and tie policies |
| Group and transform | [GroupBy](https://pandas.pydata.org/docs/user_guide/groupby.html) reductions and transforms | [Window expressions](https://docs.pola.rs/user-guide/expressions/window-functions/) | [Grouped reductions](API.md#groups) and quantiles | Row-aligned reductions and grouped rolling windows |
| Statistics | Variance, correlation and [windows](https://pandas.pydata.org/docs/user_guide/window.html) | Statistical expressions and rolling aggregates | [Checked sums and descriptive statistics](API.md#numeric-summaries) | Dispersion, correlation matrices and exponential weighting |
| Join and reshape | Merge, pivot, melt and explode | Joins, pivots, unpivot and explode | [Lookup, many-to-many and as-of joins](API.md#joins), pivot and unpivot | Grouped as-of joins, list expansion and aggregation during pivot |
| Time series | [Datetime indexes and resampling](https://pandas.pydata.org/docs/user_guide/timeseries.html) | Temporal types and dynamic grouping | [Integer timestamps and fixed intervals](API.md#fixed-width-time-series) | Calendar units, time zones and interval windows |
| Text and types | String, categorical and extension types | String, categorical, decimal and nested types | [Seven flat column types](API.md#typed-columns) and generic row types | Text kernels, categories, decimal, list and struct columns |
| File exchange | [CSV, Parquet, JSON, SQL and more](https://pandas.pydata.org/docs/user_guide/io.html) | [File and database readers](https://docs.pola.rs/user-guide/io/) | [CSV](API.md#csv), [Arrow IPC](API.md#arrow-ipc) and [Parquet](API.md#parquet) | Column projection, Zstandard, JSON Lines and database adapters |
| Execution | Eager operations and chunked readers | [Lazy optimization](https://docs.pola.rs/user-guide/lazy/optimizations/) and [streaming](https://docs.pola.rs/user-guide/concepts/streaming/) | [Lazy row pipelines](API.md#lazy-execution) with early limits | File scans, predicate pushdown, plan inspection and bounded-memory joins |

## Longer term

- **Expressions and query planning.** Reuse named operations in lazy file scans. Expose the projected columns and pushed predicates so a caller can inspect the plan.
- **Interoperability.** Add Zstandard, JSON Lines and nested data with independent round-trip fixtures. Keep unsupported logical types explicit.
- **Verification.** Extend [AnTT coverage](API.md#proofs) from rolling window alignment to the integer totals themselves. Add contracts for stable top-k selection and row-aligned grouping.
- **Scale.** Track peak memory and elapsed time on compact and sparse keys, wide files and large joins. Establish a single-thread baseline before evaluating parallel execution.
