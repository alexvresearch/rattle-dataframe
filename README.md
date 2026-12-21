<p align="center">
  <img src="assets/dataframe.svg" width="96" alt="">
</p>
<h1 align="center">DataFrames for Rattle</h1>
<p align="center">
  <strong><a href="docs/README.md">Documentation</a></strong> ·
  <a href="API.md">API reference</a> ·
  <a href="examples/">Examples</a> ·
  <a href="benchmarks/README.md">Benchmarks</a> ·
  <a href="ROADMAP.md">Roadmap</a> ·
  <a href="docs/history.md">Project history</a>
</p>

**rattle-dataframe** is an independent DataFrame library for [Rattle](https://github.com/anthropics/rattle).
Read CSV, Apache Arrow IPC and Parquet, run lazy queries, join tables and
analyze time series.

A `DataFrame<T>` uses your row type as its schema. Write filters and
aggregations as Rattle functions, with field names and types checked at
compile time. Use [named expressions](docs/expressions.md) on nullable
`RecordBatch` columns to clean [text and categories](docs/text.md) or group
by [calendar period](docs/dates.md). A [lazy file query](docs/scans.md)
can skip Parquet row groups and build a [report](docs/reports.md)
across batches.

## Installation

[Add the library to a Rattle project](docs/getting-started.md#add-the-library-to-a-rattle-project)
or try the example with Docker. The container requires Linux x86-64 with AVX2.

```sh
git clone https://github.com/alexvresearch/rattle-dataframe.git
cd rattle-dataframe
./run
```

## Quick start

The [example](examples/quickstart.rt) computes the minimum, maximum and mean temperature for each city.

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

## Documentation

Start with the [user guide](docs/README.md) or go straight to
[CSV](docs/csv.md), [reading in batches](docs/reading.md), [filtering and lazy queries](docs/queries.md),
[grouped statistics and windows](docs/statistics.md) or [joins and pivots](docs/joins.md).

See the [AnTT proofs](API.md#proofs) for the guarantees on individual operations
and the [pandas and Polars benchmarks](benchmarks/README.md) for timings and workloads.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for local testing and pull requests.

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the [Apache License 2.0](LICENSE).
