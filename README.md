# Rattle DataFrame

[![CI](https://github.com/alexvresearch/rattle-dataframe/actions/workflows/check.yml/badge.svg)](https://github.com/alexvresearch/rattle-dataframe/actions/workflows/check.yml)

[API reference](API.md) · [Examples](examples/) · [Benchmarks](benchmarks/) · [Installation](#installation) · [Formal verification](API.md#proofs)

**rattle-dataframe** is a library for tabular data analysis in [Rattle](https://github.com/anthropics/rattle). A `DataFrame<T>` stores rows in memory as a `Vec<T>`. Define your schema with a struct or tuple, then run transformations eagerly or build a [lazy pipeline](API.md#lazy-execution).

- [Read and write CSV](API.md#csv) with named columns and explicit type conversion.
- [Transform rows](API.md#transformations) with filters, projections, stable sorting, deduplication and missing-value handling.
- [Aggregate by key](API.md#groups) with counts, [integer and floating-point summaries](API.md#numeric-summaries) or a custom function. Compute [rolling and cumulative statistics](API.md#windows) in row order.
- [Reshape tables](API.md#reshaping) with pivot and unpivot, concatenate rows, or combine tables with [left, semi and anti joins](API.md#joins).

## DataFrame API

Keep positive values, summarize each group and sort by descending sum.

```rust
#![dialect(Rust)]

use dataframe::DataFrame;

fn main() {
    let df = DataFrame::new(vec![
        ("a", 3i64), ("b", 7), ("a", -1), ("b", 5), ("a", 1),
    ]);

    let summary = df
        .filter(|(_, value)| *value > 0)
        .group_by(|(key, _)| *key)
        .describe(|(_, value)| *value)
        .sort_by_key(|(_, stats)| -stats.sum);

    println!("group,count,sum,mean");
    for (key, stats) in summary.rows() {
        println!("{key},{},{},{}", stats.count, stats.sum, stats.mean);
    }
}
```

```text
group,count,sum,mean
b,2,12,6
a,2,4,2
```

### Lazy execution

Use `lazy()` to filter and project rows in one pass. This query stops after two matches and leaves the original table available.

```rust
let df = DataFrame::new(vec![("a", 3i64), ("b", -1), ("c", 7), ("d", 5)]);
let keys = df.lazy()
    .filter(|row| row.1 > 0)
    .select(|row| row.0)
    .limit(2)
    .collect();

assert_eq!(keys.rows(), &["a", "c"]);
```

## Performance

The [benchmarks against pandas and Polars](benchmarks/) cover filtering, floating-point summaries, grouped sums and CSV parsing on 100,000 and one million rows. They include the queries, raw timings and instructions for reproducing the comparison.

## Installation

### Run with Docker

The [runner](run) downloads a pinned [Rattle toolchain](https://github.com/rattle-tools/rattle-toolchain) for Linux x86-64 with AVX2.

```sh
git clone https://github.com/alexvresearch/rattle-dataframe.git
cd rattle-dataframe
./run
```

`./run` executes the [example above](examples/quickstart.rt). To group a CSV file by its `group` column and summarize its integer `value` column, run the [CSV example](examples/summarize.rt).

```sh
./run examples/summarize.rt < examples/data.csv
```

### Use with Bazel

Clone this repository next to your Rattle project. Add the dependency to your project's `MODULE.bazel`.

```starlark
bazel_dep(name = "rattle_dataframe")
local_path_override(
    module_name = "rattle_dataframe",
    path = "../rattle-dataframe",
)
```

Add `"@rattle_dataframe//:dataframe"` alongside `"@rattle//library/std"` in your target's `deps`. Import the library with `use dataframe::DataFrame;`.

## Development

```sh
./run test       # DataFrame tests
sh tests/cli.sh  # examples and error handling
./run prove      # AnTT contract checks
```

The library includes [AnTT proofs](API.md#proofs) for concatenation, left joins, key partitions and checked group sums. Examples and runtime tests compile with `--unproved`.
