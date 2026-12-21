# rattle-dataframe

Filter, join and group a `Vec<T>` in [Rattle](https://github.com/anthropics/rattle). A `DataFrame<T>` stores your rows in memory. Use ordinary structs or tuples and pick fields with closures.

## Unpaid balances by customer

Try [balances.rt](examples/balances.rt) with Git and Docker. The first run pulls a [Rattle image](https://github.com/rattle-tools/rattle-toolchain) for Linux x86-64 with AVX2.

```sh
git clone https://github.com/alexvresearch/rattle-dataframe.git
cd rattle-dataframe
./run examples/balances.rt
```

```text
Ada owes 750 cents
Ben owes 100 cents
```

Ben paid invoice 2. Its ID appears twice in the payment list, but `partition_by_key` only checks whether the ID is present. That leaves invoice 4 as Ben's only unpaid bill.

```rust
#![dialect(Rust)]

use dataframe::DataFrame;

struct Invoice {
    id: u32,
    customer: &'static str,
    cents: i64,
}

fn main() {
    let invoices = DataFrame::new(vec![
        Invoice { id: 1, customer: "Ada", cents: 500 },
        Invoice { id: 2, customer: "Ben", cents: 900 },
        Invoice { id: 3, customer: "Ada", cents: 250 },
        Invoice { id: 4, customer: "Ben", cents: 100 },
    ]);
    let paid = DataFrame::new(vec![2, 2]);

    let split = invoices.partition_by_key(&paid, |bill| bill.id, |id| *id);
    let balances = split.unmatched
        .group_sum(|bill| bill.customer, |bill| bill.cents)
        .unwrap();

    for (name, cents) in balances.rows() {
        println!("{name} owes {cents} cents");
    }
}
```

Edit the example or save your own program as `report.rt` and run `./run report.rt`.

## Working with rows

| Method | Result |
| --- | --- |
| `filter(keep)` | A new table of cloned rows that pass the predicate. |
| `select(project)` | A new table with one computed value per input row. |
| `sort_by_key(key)` | A stable sort that consumes the table. |
| `partition_by_key(&right, left_key, right_key)` | Split left rows into `matched` and `unmatched` tables. Both borrow left rows in input order. |
| `left_join(&right, left_key, right_key)` | Attach a matching right row or `None` to each left row. The first repeated right key returns `Err(DuplicateKey(key))`. |
| `group_sum(key, value)` | One `(key, i64)` per group in key order. The first addition that overflows returns `Err(SumOverflow(key))`. |

Use `rows()` to borrow the rows or `into_rows()` to take the vector back without cloning. For optional keys, `None` matches `None`.

[Sales by region](examples/sales.rt) uses a left join to attach customer data. [Payment reconciliation](examples/reconcile.rt) reads [invoice records](examples/invoices.txt) from stdin and flags payments without invoices.

```sh
./run example
./run examples/reconcile.rt < examples/invoices.txt
```

## Add to a Rattle project

Clone this repository beside your project and add the following to your project's `MODULE.bazel`.

```starlark
bazel_dep(name = "rattle_dataframe")
local_path_override(
    module_name = "rattle_dataframe",
    path = "../rattle-dataframe",
)
```

Add `"@rattle_dataframe//:dataframe"` to your Bazel target's `deps` alongside `"@rattle//library/std"`. Import the type with `use dataframe::DataFrame;`.

## Tests and proofs

```sh
./run test        # library tests
sh tests/cli.sh   # example output and error handling
./run prove       # check the library's AnTT proofs
```

The examples and tests compile with `--unproved`. The separate proof check covers the [library contracts](src/lib.rt) for joins, partitions and sums. For example, a successful left join [preserves every left row in order](proofs/Invariants.antt). The [specifications](specs/Lib.antt) for matches and totals rely on the key comparator and the postconditions of your selectors.
