<p align="center">
  <img src="assets/dataframe.svg" width="96" alt="">
</p>
<h1 align="center">DataFrames for Rattle</h1>
<p align="center">Read, join and summarize tables in memory or across files.</p>
<p align="center">
  <a href="https://github.com/alexvresearch/rattle-dataframe/releases/latest"><img src="https://img.shields.io/github/v/release/alexvresearch/rattle-dataframe" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/alexvresearch/rattle-dataframe" alt="Apache License 2.0"></a>
</p>
<p align="center">
  <strong><a href="#quick-start">Quick start</a></strong> ·
  <a href="docs/README.md">Documentation</a> ·
  <a href="API.md">API reference</a> ·
  <a href="#examples">Examples</a> ·
  <a href="#compare-with-pandas-and-polars">Benchmarks</a> ·
  <a href="#contributing">Get help</a>
</p>

**rattle-dataframe** brings familiar pandas and Polars workflows to
[Rattle](https://github.com/anthropics/rattle). Use your own row type
with `DataFrame<T>` for compile-time checks, or write [named expressions](docs/expressions.md)
over nullable `RecordBatch` columns. A [lazy query](docs/scans.md) can
skip Parquet row groups and [join a lookup table](docs/file-joins.md)
as each batch arrives.

See the [changelog](CHANGELOG.md) for changes since 0.5.0.

## Installation

[Add the library to a Rattle project](docs/getting-started.md#add-the-library-to-a-rattle-project)
or try the example with Docker. The supported build uses the pinned Linux
x86-64 toolchain with AVX2. On Apple silicon it runs under translation.
The community macOS port is outside the tested configuration.
You can also [use a compiler that you built](docs/getting-started.md#use-a-compiler-that-you-built)
from Anthropic's source, without Docker.

```sh
git clone --branch v0.5.0 https://github.com/alexvresearch/rattle-dataframe.git
cd rattle-dataframe
./run
```

The library is written in plain Rattle. On main, `./run prove` checks the
[contracts](API.md#proofs) of every library crate, including the optional
regex crate. Version 0.5.0 omits that optional target. `./run` compiles
examples with `--unproved`.

Three operations have narrower guarantees. For `parquet::visit_filtered_i64`,
the proof covers the reversed-bounds error. On success the returned count
is at most 16,384. The code caps callbacks at that number, but the proof
does not track the calls or which rows they receive. `Scan::sum_csv_spilling` and
`RecordBatch::join_with_budget` require an unused path in a private directory.
Their proofs do not guarantee the values read back from the temporary file.
All three operations can panic.

## Quick start

The [example](examples/quickstart.rt) computes the minimum, maximum and mean temperature for each city.

```rust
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

## Examples

| Task | Example | Guide |
| --- | --- | --- |
| Sort tickets with missing deadlines and priorities (main) | [tickets.rt](examples/tickets.rt) | [Null placement](docs/reports.md#choose-where-nulls-go) |
| Summarize shipments across batches (main) | [shipments.rt](examples/shipments.rt) | [Grouping in memory](docs/reports.md#group-in-memory-batches) |
| Rank lap times within each heat (main) | [heats.rt](examples/heats.rt) | [Competition, dense and average ranks](docs/windows.md#rank-lap-times-within-each-heat) |
| Rank totals and break ties by customer (main) | [ranked.rt](examples/ranked.rt) | [Breaking ties](docs/reports.md#break-ties-with-another-column) |
| Sort invoice totals by customer (main) | [ordered.rt](examples/ordered.rt) | [Ordering a report](docs/reports.md#sort-the-finished-report) |
| Track delays by route and direction | [delays.rt](examples/delays.rt) | [JSON Lines](docs/jsonl.md#track-delays-by-route) |
| Combine CSV and JSON Lines readings by station | [stations.rt](examples/stations.rt) | [Time windows](docs/time-windows.md#a-five-minute-mean) |
| Move fees between formats without rounding (main) | [JSON Lines → Arrow IPC → Parquet](docs/columnar.md#move-exact-fees-between-formats) | [Nested data by format](API.md#lists-and-structs) |
| Convert between Arrow IPC and Parquet | [convert.rt](examples/convert.rt) | [File conversion](docs/columnar.md#convert-a-file-on-disk) |
| Summarize NYC taxi trips by borough | [trips.rt](examples/fieldwork/trips.rt) | [Public datasets](examples/fieldwork/) |

### Query a stream

The transit example fills missing readings from estimates and computes a
lag and rolling mean across batches. The station example calculates a
five-minute mean per station and joins the results to a city directory.

```sh
./run examples/delays.rt < examples/arrivals.jsonl
./run examples/stations.rt
```

[Browse all examples](examples/).

## Compare with pandas and Polars

On one million rows, the filter kept 499,554 values in input order.
The grouped sum returned 1,024 keys in sorted order. The table shows
**median milliseconds** across 15 rounds, with output checks outside
the timer. Lower is faster.

| Workload | Rattle | pandas 3.1.2 | Polars 2.2.0 |
| --- | ---: | ---: | ---: |
| Filter and project in memory, fused | 0.601 | 2.702 | 1.795 |
| Filter and project in memory, lazy | 2.852 | 2.702 | 1.795 |
| Parse CSV, filter and project | 18.651 | 34.491 | 26.538 |
| Group and sum integer columns | 1.335 | 8.712 | 4.917 |
| Group and sum with the generic API | 8.481 | 8.712 | 4.917 |

Both peers finished the in-memory filter sooner than Rattle's lazy
pipeline. The fused `filter_select` had the lowest median for the same
result. For grouping, `group_sum_i64` specializes in integer keys and
values. The generic method accepts any ordered key.

We measured [revision 9f1e3e1](https://github.com/alexvresearch/rattle-dataframe/tree/9f1e3e147cafdb239cf86d8bd608dab5c3e4303e), the code of 0.3.0,
on one Linux x86-64 Docker CPU under Rosetta on an Apple M4 Pro.
Translation can affect the engines differently. See the [raw samples](benches/paths-9f1e3e1-rows.json),
[method, ranges and slower paths](benches/paths.md) and [CSV and Parquet reports](benches/fieldwork.md).

## Documentation

Start with the [user guide](docs/README.md) or go straight to
[column selectors](docs/selectors.md), [compact nullable columns](docs/compact.md),
[grouped as-of joins](docs/asof.md) and [grouped windows](docs/windows.md).

The [machine learning example](https://github.com/alexvresearch/rattle-machine-learning/blob/main/examples/integrations/train.rt)
uses DataFrame to read a CSV file and select features and labels by name.

[Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Project history](docs/history.md)

## Contributing

Ask [usage questions](https://github.com/alexvresearch/rattle-dataframe/discussions),
[report a bug](https://github.com/alexvresearch/rattle-dataframe/issues)
or follow the [contribution guide](CONTRIBUTING.md) to test and submit a change.

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the [Apache License 2.0](LICENSE).
