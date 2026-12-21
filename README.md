<p align="center">
  <img src="assets/dataframe.svg" width="104" alt="">
</p>
<h1 align="center">DataFrames for Rattle</h1>
<p align="center"><strong>Typed rows, nullable columns and time series</strong></p>
<p align="center">
  <a href="#installation">Installation</a> ·
  <a href="API.md">API reference</a> ·
  <a href="examples/">Examples</a> ·
  <a href="benchmarks/">Benchmarks</a>
</p>

**rattle-dataframe** is an independent data analysis library for [Rattle](https://github.com/anthropics/rattle).
Read CSV, Arrow IPC and Parquet, filter records, join tables and summarize time series.

A `DataFrame<T>` owns a vector of rows. The row type is the schema.
Select columns with ordinary Rattle functions and use the compiler to check
field names and types. A [`RecordBatch`](API.md#typed-columns) stores named, nullable
columns for file exchange and column operations. Several table operations include
[machine-checked proofs](API.md#proofs).

## Quick start

Compute the minimum, maximum and mean temperature for each city.

```rust
#![dialect(Rust)]

use dataframe::DataFrame;

fn main() {
    let temperatures = DataFrame::new(vec![
        ("Oslo", 8.0f64), ("Lima", 19.0), ("Oslo", 12.0),
        ("Lima", 22.0),   ("Bern", 14.0), ("Bern", 16.0),
    ]);

    let daily = temperatures
        .group_by(|row| row.0)
        .describe_f64(|row| row.1)
        .unwrap();

    println!("city  min  max  mean");
    for (city, t) in daily.rows() {
        println!("{city}  {:>3}  {:>3}  {:>4}", t.min, t.max, t.mean);
    }
}
```

```text
city  min  max  mean
Bern   14   16    15
Lima   19   22  20.5
Oslo    8   12    10
```

## DataFrame operations

| API | Operations |
| --- | --- |
| [CSV](API.md#csv) | Read [typed records](API.md#typed-rows) or string tables and write CSV. |
| [Columnar data](API.md#typed-columns) | Select and mask nullable columns. Read and write [Arrow IPC](API.md#arrow-ipc) and [Parquet](API.md#parquet). |
| [Selection](API.md#transformations) | Filter rows, compute columns, sort, remove duplicates and fill missing values. |
| [Aggregation](API.md#groups) | Group by key, compute [checked sums](API.md#checked-group-sums), [quantiles](API.md#medians-and-quantiles) and summary statistics or supply a custom reduction. |
| [Time series](API.md#fixed-width-time-series) | Resample observations into time buckets or align timestamped tables with [as-of joins](API.md#as-of-joins). |
| [Windows](API.md#windows) | Calculate cumulative sums, rolling sums and moving averages. |
| [Reshaping](API.md#reshaping) | Pivot long data into a wide table and unpivot observed values. |
| [Combining tables](API.md#joins) | Concatenate tables or use inner, left, right, full, semi and anti joins. |

### Filtering rows

To project every match in one pass, use [`filter_select`](API.md#transformations).
It batches the predicate checks and computes the result only for matching rows.

```rust
let cities = temperatures.filter_select(|r| r.1 >= 16.0, |r| r.0);
assert_eq!(cities.rows(), &["Lima", "Lima", "Bern"]);
```

### Lazy queries

A [lazy query](API.md#lazy-execution) applies each operation as it reads a row.
This query stops after the first two temperatures above 15 °C.

```rust
let warm = temperatures.lazy()
    .filter(|row| row.1 > 15.0)
    .select(|row| row.1)
    .limit(2)
    .collect();

assert_eq!(warm.rows(), &[19.0, 22.0]);
```

### Formal verification

The [AnTT proofs](API.md#proofs) cover row slicing, filtering, projections,
concatenation, left joins, key partitions, grouped sums and cumulative totals.
For example, `filter` preserves the order of matching rows, and
`try_select` returns the first projection error. The rolling window proofs
establish where results are present and how zero-width windows fail.

## Performance

The tables show median milliseconds for **one million rows** on one logical CPU.
Lower is faster. Rattle, pandas 3.1.2 and Polars 2.2.0 ran in Linux x86-64 Docker
under Rosetta on an Apple M4 Pro.

### Filtering and summaries

The filter keeps 499,554 rows with a positive value and computes `3 * value + key`.
The summary returns count, sum, minimum, maximum and mean. Each timing covers 20 runs.

| Query | Rattle | pandas | Polars |
| --- | ---: | ---: | ---: |
| Filter and project with `filter_select` | 1.45 | 3.04 | 1.91 |
| Read CSV, filter and project | 20.43 | 36.45 | 26.76 |
| Float summary with `describe_f64` | 1.59 | 4.87 | 1.00 |
| Float summary with `describe_f64_pairwise` | 0.55 | 4.87 | 1.00 |

The default summary uses compensated summation. The [pairwise method](API.md#numeric-summaries)
can lose precision under cancellation. All engines returned identical results for the exact
binary fractions in this dataset. The [filter benchmarks](benchmarks/README.md#filtering)
also compare eager and lazy queries at three selectivities.

### Integer grouping

The query sums an `i64` column by integer ID and returns the totals in ascending ID order.
These [earlier measurements](benchmarks/README.md#integer-grouping) use 12 runs per distribution.

| Distinct IDs | Distribution | Rattle | pandas | Polars |
| ---: | --- | ---: | ---: | ---: |
| 1,024 | Compact | 1.59 | 9.50 | 5.33 |
| 99,995 | Compact | 3.36 | 17.05 | 19.98 |
| 99,995 | Widely spaced | 7.09 | 26.04 | 20.80 |
| 632,406 | Compact | 37.28 | 50.06 | 50.49 |

Rattle uses [`group_sum_i64`](API.md#checked-group-sums). The widely spaced case multiplies
each ID by 1,000,003 without changing which rows belong to each group.

See the [benchmark report](benchmarks/) for measured revisions, ranges, raw samples and
reproduction commands. These results cover single-CPU execution under translation.

## Installation

### Add to a Rattle project

Clone this repository next to your project. In `MODULE.bazel`, declare the local dependency.

```starlark
bazel_dep(name = "rattle_dataframe")
local_path_override(
    module_name = "rattle_dataframe",
    path = "../rattle-dataframe",
)
```

Add `"@rattle_dataframe//:dataframe"` alongside `"@rattle//library/std"` in the
target's `deps`. Import the table type with `use dataframe::DataFrame;`.

### Try the examples with Docker

The [runner](run) uses the [Rattle toolchain](https://github.com/rattle-tools/rattle-toolchain)
for Linux x86-64 with AVX2.

```sh
git clone https://github.com/alexvresearch/rattle-dataframe.git
cd rattle-dataframe
./run
```

The default example runs the [temperature query](examples/quickstart.rt).
The [CSV example](examples/summarize.rt) reads a table from standard input.

```sh
./run examples/summarize.rt < examples/data.csv
```

The [file converter](examples/convert.rt) reads an Arrow IPC file and writes Snappy-compressed
Parquet, or performs the reverse conversion. It needs at least one batch or row group,
which may have zero rows. See the [supported types](API.md#parquet).

```sh
./run examples/convert.rt < readings.arrow > readings.parquet
./run examples/convert.rt < readings.parquet > copy.arrow
```

## Contributing

```sh
./run check              # Run tests, examples and AnTT checks
sh tests/interop/run.sh  # Cross-read files with PyArrow
./run benchmark          # Compare with pandas and Polars
```

See the [contribution guide](CONTRIBUTING.md) for setup, regression tests and pull requests.

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the [Apache License 2.0](LICENSE).
