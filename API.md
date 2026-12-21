# DataFrame API

Import `dataframe::DataFrame` in a Rattle program. Each table owns a vector of rows of one type `T`. Methods run immediately. A selector is a function that reads a row, such as `|row| row.city` for a struct or `|(city, _)| *city` for a tuple.

[Rows](#rows) · [Transformations](#transformations) · [Groups](#groups) · [Windows](#windows) · [Reshaping](#reshaping) · [Joins](#joins) · [CSV](#csv) · [Proofs](#proofs)

## Rows

| Call | Result |
| --- | --- |
| `DataFrame::new(rows)` | Move a `Vec<T>` into a table. |
| `df.rows()` | Borrow all rows as `&[T]`. |
| `df.len()`, `df.is_empty()` | Get the number of rows or check for an empty table. |
| `df.head(n)`, `df.tail(n)` | Borrow up to `n` rows from either end. |
| `df.slice(start, len)` | Borrow at most `len` rows starting at a zero-based offset. An offset past the end returns an empty slice. |
| `df.into_rows()` | Consume the table and take back the vector without cloning. |

## Transformations

| Call | Behavior |
| --- | --- |
| `df.select(project)` | Compute one new row per input row. The output type can differ from `T`. |
| `df.filter(keep)` | Clone rows that satisfy the predicate, in input order. Requires `T: Clone`. |
| `df.filter_map(project)` | Keep the value inside each `Some` and skip each `None`. |
| `df.try_select(project)` | Collect successful conversions into a table. Stop at the first `Err` and return that error. |
| `df.sort_by_key(key)` | Consume the table and sort it stably in ascending key order. |
| `df.unique_by(key)` | Consume the table and keep only the first row for each key, in input order. |
| `df.concat(other)` | Consume two tables of the same row type. Append the second table after the first. |

For a `DataFrame<Option<T>>`, `drop_missing()` removes missing entries and `fill_missing(value)` replaces them. Both return `DataFrame<T>` and require `T: Clone`. To work with one optional field, project it first.

```rust
let df = DataFrame::new(vec![("a", Some(2)), ("b", None), ("c", Some(0))]);
let values = df.select(|row| row.1);
assert_eq!(values.drop_missing().rows(), &[2, 0]);
assert_eq!(values.fill_missing(-1).rows(), &[2, -1, 0]);
```

## Groups

`df.group_by(key)` builds a reusable `GroupBy` that borrows the input. Groups appear in key order. Rows within each group keep their original order. Aggregations clone the keys and return a `DataFrame<(K, U)>` with one result per group.

```rust
let df = DataFrame::new(vec![("b", 3i64), ("a", 9), ("b", 1)]);
let groups = df.group_by(|row| row.0);
assert_eq!(groups.count().rows(), &[("a", 1), ("b", 2)]);
let first = groups.agg(|rows| rows[0].1);
assert_eq!(first.rows(), &[("a", 9), ("b", 3)]);
```

- `groups.count()` returns the number of rows in each group as a `usize`.
- `groups.agg(reduce)` calls your function once per nonempty group with a slice of row references, `&[&T]`.
- `groups.describe(value)` computes a `Summary` per group for an `i64` selector.
- `df.describe(value)` computes one `Option<Summary>` for the whole table. Empty input returns `None`.

A `Summary` has `count: usize`, `min: i64`, `max: i64`, `sum: i128` and `mean: f64`. The mean uses the exact integer total before conversion to floating point.

Use `df.group_sum(key, value)` when totals must fit in `i64`. It accumulates in input order without storing groups of borrowed rows. It returns `Ok(DataFrame<(K, i64)>)` in key order or `Err(SumOverflow(key))` at the first out-of-range addition. A later cancellation cannot undo that error.

[Grouped query](examples/quickstart.rt) · [Aggregation tests](tests/group.rt)

## Windows

Window methods read an `i64` value per row in the current order. Sort by time first if the input is unsorted. Each result aligns with the corresponding input row.

| Call | Output |
| --- | --- |
| `df.cumulative_sum(value)` | Running `i128` total including the current row. |
| `df.rolling_sum(width, value)` | Trailing `i128` sum, or `None` until the window fills. |
| `df.rolling_mean(width, value)` | Trailing `f64` mean, or `None` until the window fills. |

Both rolling methods return `Err(ZeroWindow)` for width zero. A width larger than the table yields an all-missing column.

```rust
let df = DataFrame::new(vec![1i64, 5, -3, 8]);
let means = df.rolling_mean(2, |n| *n).unwrap();
assert_eq!(means.rows(), &[None, Some(3.0), Some(1.0), Some(2.5)]);
```

## Reshaping

`df.pivot(row_key, column_key, value)` returns a `Result<PivotTable<R, C, V>, DuplicateCell<R, C>>`. A repeated coordinate fails even if both values are equal. Aggregate repeated coordinates first if they should share a cell.

```rust
let df = DataFrame::new(vec![("a", 1, 7), ("a", 2, 0), ("b", 1, 3)]);
let wide = df.pivot(|r| r.0, |r| r.1, |r| r.2).unwrap();
assert_eq!(wide.columns(), &[1, 2]);
assert_eq!(wide.rows()[1], ("b", vec![Some(3), None]));
assert_eq!(wide.unpivot().rows(), df.rows());
```

Both axes are sorted by key. Each row contains the row key and one `Option<V>` per column. The table is dense, so memory grows with the product of the distinct key counts. `wide.unpivot()` consumes the table and emits observed cells in row-key then column-key order.

## Joins

Use `left_join` to attach right-hand data. Use `partition_by_key` for a membership test.

| Call | Output | Duplicate right key |
| --- | --- | --- |
| `left.left_join(&right, left_key, right_key)` | On success, one `(&T, Option<&R>)` per left row. Both input tables stay borrowed. | Returns `Err(DuplicateKey(key))` for the first repeat, including unused keys. |
| `left.partition_by_key(&right, left_key, right_key)` | A `KeyPartition` with `matched` and `unmatched` tables. Only the left input stays borrowed. | Counts as one match. |

Both preserve left order. Keys use `Ord`. For optional keys, `None` matches `None`. Strings compare without Unicode normalization.

[Left join](examples/sales.rt) · [Semi-join and anti-join](examples/balances.rt)

## CSV

`dataframe::csv::parse(text)` reads a header and comma-separated UTF-8 records into a `CsvTable`. Its `columns` are strings and its `rows` are a `DataFrame<Vec<String>>`. Empty fields stay empty strings. Convert values explicitly with `try_select` when you need typed rows.

```rust
let table = dataframe::csv::parse("name,n\na,7\nb,3\n").unwrap();
let n = table.column_index("n").unwrap();
let numbers = table.rows.try_select(|row| row[n].parse::<i64>()).unwrap();
assert_eq!(numbers.rows(), &[7, 3]);
```

- `column_index(name)` returns a zero-based position or `None`.
- `to_csv()` checks the header and row widths, quotes special characters and writes LF record endings.
- Fields can contain quoted commas, escaped double quotes and quoted line breaks. Whitespace is preserved.
- `CsvError` distinguishes `MissingHeader`, `DuplicateColumn`, `InvalidQuote` and `Width`. Error positions count records and fields from one, including the header.

[CSV input and output](examples/summarize.rt) · [CSV tests](tests/csv.rt)

## Proofs

`./run prove` checks the [library contracts](src/lib.rt) with Bazel and AnTT. The [specifications](specs/Lib.antt) and [invariants](proofs/Invariants.antt) cover left joins, key partitions and checked grouped sums. [Concatenation](src/rows.rt) preserves the full sequence of the first input followed by the second.

A successful left join preserves every left row in order. The two partition lengths add up to the input length. Claims about matching, group assignment and totals depend on the key comparator and on what the supplied functions promise about their results.

The [runtime tests](tests/) and examples use `--unproved`. CSV, pivoting, windows and descriptive statistics have runtime coverage without formal specifications of their results.
