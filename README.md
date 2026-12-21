# Rattle DataFrame

[![Rattle checks](https://github.com/alexvresearch/rattle-dataframe/actions/workflows/check.yml/badge.svg)](https://github.com/alexvresearch/rattle-dataframe/actions/workflows/check.yml)

**A typed DataFrame library for [Anthropic’s Rattle programming language](https://github.com/anthropics/rattle).** Filter rows, project columns, sort, join tables and group by key. The library includes [AnTT specifications](specs/Lib.antt) and [proofs](proofs/Invariants.antt) for many-to-one left joins and checked integer sums.

[Quick start](#quick-start) · [Left joins](#many-to-one-left-joins) · [API](#dataframe-api) · [Formal verification](#what-rattle-proves) · [Bazel](#use-in-a-rattle-project)

## How a join can turn $30 into $60

Two orders for customer 7 are worth $10 and $20. If the customer table lists that ID twice, a SQL left join pairs each order with both customer records. Summing the four rows gives $60.

`left_join` returns `Err(DuplicateKey(7))` as soon as it sees the second customer record. Repeated orders are fine. A missing customer leaves the order in the result with `None`.

## Quick start

With Git and Docker running, try the [sales example](examples/sales.rt).

```sh
git clone https://github.com/alexvresearch/rattle-dataframe.git
cd rattle-dataframe
./run example
```

The example groups revenue by region. A region named `"Unknown"` gets its own total. An order with no customer keeps the key `None` until display.

```rust
#![dialect(Rust)]

use dataframe::DataFrame;

fn main() {
    let sales = DataFrame::new(vec![(7, 10i64), (7, 20), (8, 5), (9, 11)]);
    let customers = DataFrame::new(vec![(7, "West"), (9, "Unknown")]);

    let joined = sales.left_join(&customers, |s| s.0, |c| c.0).unwrap();
    let totals = joined.group_sum(|pair| pair.1.map(|c| c.1), |pair| pair.0.1).unwrap();

    for (region, amount) in totals.rows() {
        match region {
            Some(name) => println!("Region {name}: {amount}"),
            None => println!("Unmatched: {amount}"),
        }
    }
}
```

```text
Unmatched: 5
Region Unknown: 11
Region West: 30
```

To try another query, save a single-file program as `report.rt` and run `./run report.rt`. The runner compiles `dataframe` as a separate crate.

### Linux toolchain

The [runner](run) pins the [community Rattle 0.2.0 full image](https://github.com/rattle-tools/rattle-toolchain) by digest. It packages the x86-64 Linux compiler for [upstream commit 3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56) and a Bazel proof cache. Docker pulls the image once. Each run mounts only the required inputs read-only and disables container networking.

Use Linux/amd64 with AVX2 support. On Apple silicon, we also ran the example, tests and proof checks in a Colima Linux VM with VZ, Rosetta, 8 CPUs and 20 GiB of RAM. Other emulators may lack the required instructions.

## Many-to-one left joins

Use this join when each left row can match at most one right row. The same constraint is available in [pandas merge](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.merge.html) with `validate="many_to_one"` and [Polars join](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.join.html) with `validate="m:1"`.

| Input | Result |
| --- | --- |
| Two sales for the same customer | Two output rows, in sale order |
| No matching customer | The sale paired with `None` |
| Two customers with the same key | `Err(DuplicateKey(key))`, even if no sale uses that key |
| Empty customer table | Every sale paired with `None` |

The join builds a `BTreeMap` of the right rows, then visits the left rows once. Output pairs borrow both inputs, so keep both tables alive while using the result. The example uses `unwrap()` on fixed data. For external data, handle the error and inspect the offending key.

## DataFrame API

`DataFrame<T>` stores rows in a `Vec<T>`. A tuple or struct defines the schema. Closures select fields directly, so a misspelled struct field is a compile error.

| Operation | Behavior |
| --- | --- |
| `DataFrame::new(rows)` | Take ownership of a vector of rows. |
| `rows()`, `len()`, `is_empty()` | Borrow the rows or inspect the table size. |
| `filter(keep)` | Clone matching rows in input order. |
| `select(project)` | Compute one new row per input row. |
| `sort_by_key(key)` | Consume the table and sort it stably. |
| `left_join(&right, left_key, right_key)` | Return pairs of borrowed rows or the first repeated right key. |
| `group_sum(key, value)` | Sum signed 64-bit integers in input order and return groups in key order. The first overflowing addition returns `Err(SumOverflow(key))`. |

## What Rattle proves

```sh
./run prove
```

Bazel checks the [library contracts](src/lib.rt) against three [AnTT specifications](specs/Lib.antt). The [loop invariants](proofs/Invariants.antt) connect each partially built table to its remaining input.

| Contract | Guarantee |
| --- | --- |
| Left row count and order | On success, projecting the left values from the pairs reconstructs the full input sequence, including duplicates. |
| Right index | Read right keys in order. Stop at the first repeated key or finish with an index of the right rows. |
| Matches | For each left row, return the lookup result from that index. A missing key produces `None`. |
| Grouped sums | Start each key at zero and add in input order. Return the ordered entries or the key of the first intermediate total outside the signed 64-bit range. |

**Selector contracts matter.** The last three checks use the key comparator and the postconditions of the supplied key and value functions. A postcondition that permits any value cannot establish which column a closure reads. The left-row count and order hold independently of that choice.

### Runtime tests

```sh
./run test
```

The [test suite](tests/main.rt) compares **14,641** pairs of tables against a linear-scan join. It covers every table of up to four rows over three keys. For sums, it checks **9,331** tables of up to five rows over two keys and three amounts (`-7`, `0`, `11`) against independent counters. Separate cases check signed overflow, underflow, stable sorting and joins across different schemas.

The example and tests use `rattle build --unproved`. They exercise concrete closures and outputs. The proof command checks the library separately. The proof claims above do not extend to the example executable, filter, projection or sorting semantics. Rattle is an [unaudited research preview](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md).

## Use in a Rattle project

If your project already builds with Rattle and Bazel, clone this repository next to it and add these lines to your `MODULE.bazel`.

```starlark
bazel_dep(name = "rattle_dataframe")
local_path_override(
    module_name = "rattle_dataframe",
    path = "../rattle-dataframe",
)
```

Add `"@rattle_dataframe//:dataframe"` to your target’s `deps` alongside `"@rattle//library/std"`. Import the public types with `use dataframe::{DataFrame, DuplicateKey, SumOverflow};`.
