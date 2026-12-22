<p align="center">
  <img src="assets/dataframe.svg" width="96" alt="">
</p>
<h1 align="center">DataFrames for Rattle</h1>
<p align="center">
  <strong><a href="docs/README.md">Documentation</a></strong> ·
  <a href="API.md">API reference</a> ·
  <a href="examples/">Examples</a> ·
  <a href="#compare-with-pandas-and-polars">Benchmarks</a> ·
  <a href="ROADMAP.md">Roadmap</a> ·
  <a href="docs/history.md">Project history</a>
</p>

**rattle-dataframe** is an independent DataFrame library for [Rattle](https://github.com/anthropics/rattle).
Read CSV, JSON Lines, Apache Arrow IPC and Parquet. Run lazy queries,
[join tables by column name](docs/named-joins.md) and [resample time series](docs/time-windows.md).

A `DataFrame<T>` uses your row type as its schema. Write filters and
aggregations as Rattle functions, with field names and types checked at
compile time. Use [named expressions](docs/expressions.md) on nullable
`RecordBatch` columns to clean [text and categories](docs/text.md) or group
by [calendar period](docs/dates.md). A [lazy file query](docs/scans.md)
can skip Parquet row groups, [join a lookup table](docs/file-joins.md)
and build a [report](docs/reports.md) across [files with different schemas](docs/files.md).

## Installation

[Add the library to a Rattle project](docs/getting-started.md#add-the-library-to-a-rattle-project)
or try the example with Docker. The supported build uses the pinned Linux
x86-64 toolchain with AVX2. On Apple silicon it runs under translation.
The community macOS port is outside the tested configuration.

```sh
git clone --branch v0.1.1 https://github.com/alexvresearch/rattle-dataframe.git
cd rattle-dataframe
./run
```

`./run` compiles examples with `--unproved`. Use `./run prove` to check
the library's [AnTT contracts](docs/verification.md).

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

## Query a stream

[Track delays by route and direction](docs/jsonl.md#track-delays-by-route).
The [example](examples/delays.rt) fills missing readings from estimates
and computes a lag and rolling mean across batches.

```sh
./run examples/delays.rt < examples/arrivals.jsonl
```

The [station example](examples/stations.rt) combines two file formats,
computes a five-minute mean for each station and joins the readings to
a city directory. Run it with `./run examples/stations.rt`.

## Compare with pandas and Polars

On one million rows, the filter kept 499,554 values in input order.
The grouped sum returned 1,024 keys in sorted order. The table shows
**median milliseconds** across 15 rounds, with output checks outside
the timer. Lower is faster.

| Workload | Rattle | pandas 3.1.2 | Polars 2.2.0 |
| --- | ---: | ---: | ---: |
| Filter and project in memory, fused | 1.295 | 2.872 | 1.909 |
| Filter and project in memory, lazy | 3.354 | 2.872 | 1.909 |
| Parse CSV, filter and project | 19.850 | 36.211 | 27.451 |
| Group and sum integer columns | 1.310 | 9.177 | 5.312 |
| Group and sum with the generic API | 8.753 | 9.177 | 5.312 |

Both peers finished the in-memory filter sooner than Rattle's lazy
pipeline. The fused `filter_select` had the lowest median for the same
result. For grouping, `group_sum_i64` specializes in integer keys and
values. The generic method accepts any ordered key.

We measured [revision 41cd03d](https://github.com/alexvresearch/rattle-dataframe/tree/41cd03df87edbdbcca35bf173fc0b0a9dc4362f8)
on one Linux x86-64 Docker CPU under Rosetta on an Apple M4 Pro.
Translation can affect the engines differently. See the [raw samples](benchmarks/paths-41cd03d-rows.json),
[method, ranges and slower paths](benchmarks/paths.md) and [CSV and Parquet reports](benchmarks/fieldwork.md).

The [taxi report](examples/fieldwork/) on `main` reads Zstandard-compressed
Parquet directly. The `v0.1.1` release uses a Snappy conversion.

## Documentation

Try [two end-to-end reports](examples/fieldwork/) on Palmer penguin
measurements and NYC green taxi trips. See the [user guide](docs/README.md)
for [column selectors](docs/selectors.md), [reading in batches](docs/reading.md),
[compact nullable columns](docs/compact.md), [grouped as-of joins](docs/asof.md)
or [grouped windows](docs/windows.md).

See the [AnTT proofs](API.md#proofs) for the guarantees on individual operations,
the [changelog](CHANGELOG.md) for the `0.1.1` release summary, and the
[pandas and Polars benchmarks](benchmarks/README.md) for timings and workloads.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for local testing and pull requests.

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the [Apache License 2.0](LICENSE).
