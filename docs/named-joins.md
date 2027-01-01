# Join tables by column name

[User guide](README.md) · [API reference](../API.md#named-joins) · [Row joins and pivots](joins.md)

Match observations to a station directory by network and station number.
A left join keeps an observation when the directory lacks a station.
Multiple directory entries produce multiple rows in directory order.

```rust
use dataframe::{Column, NamedJoin, RecordBatch};

let readings = RecordBatch::new(vec![
    ("network".into(), Column::Int32(vec![Some(2), Some(3), Some(2)])),
    ("station".into(), Column::Int64(vec![Some(7), Some(7), None])),
]).unwrap();
let sites = RecordBatch::new(vec![
    ("network".into(), Column::Int32(vec![Some(2), Some(2), Some(2)])),
    ("station".into(), Column::Int64(vec![Some(7), Some(7), None])),
    ("sensor".into(), Column::Int64(vec![Some(12), Some(15), Some(18)])),
]).unwrap();

let keys = ["network", "station"];
let out = readings.join_on(&sites, &keys, NamedJoin::Left).unwrap();
assert_eq!(out.int64("sensor").unwrap(), &[Some(12), Some(15), None, None]);
let missing = readings.join_on(&sites, &keys, NamedJoin::Anti).unwrap();
assert_eq!(missing.len(), 2);
```

## Choose the rows to keep

| `NamedJoin` | Result |
| --- | --- |
| `Inner` | Every matching pair |
| `Left` | Matching pairs plus one row for each unmatched left row |
| `Right` | Matching pairs plus one row for each unmatched right row |
| `Full` | Matching pairs and all unmatched rows |
| `Semi` | Each left row with at least one match, once |
| `Anti` | Each left row without a match, once |

All six follow left input order. Right and full joins append unmatched
right rows in their original order. Semi and anti joins return only left
columns. Other joins put the left columns first. Identically named key
pairs share one column, including the right-only keys of an outer join.

## Map different names and match missing keys

By default any null component prevents a match. Enable `nulls_equal`
to match nulls at the same positions in a key. Both columns survive
when the key names differ. A suffix resolves other name collisions.

```rust
use dataframe::{Column, JoinOptions, NamedJoin, RecordBatch};

let a = RecordBatch::new(vec![
    ("station".into(), Column::Int64(vec![None, Some(4)])),
    ("code".into(), Column::Int32(vec![Some(7), Some(8)])),
]).unwrap();
let b = RecordBatch::new(vec![
    ("id".into(), Column::Int64(vec![None, Some(5)])),
    ("code".into(), Column::Int32(vec![Some(2), Some(3)])),
]).unwrap();
let options = JoinOptions::new(NamedJoin::Full)
    .nulls_equal(true).suffix("_site").max_output_rows(100);
let out = a.join_with(&b, &[("station", "id")], options).unwrap();
assert_eq!(out.int32("code_site").unwrap(), &[Some(2), None, Some(3)]);
assert_eq!(out.int64("id").unwrap(), &[None, None, Some(5)]);
```

## Get the rows of a pandas merge

`merge` in pandas matches missing keys with each other. SQL, Polars and this
library do not unless you ask. Joining `[7, null, 2, 7]` to `[7, 9, 7, null]`
gives eight rows by default for `Full`, and seven in pandas. To translate a
`merge`, always add `nulls_equal(true)`:

| pandas `how` | Here, with `nulls_equal(true)` |
| --- | --- |
| `"inner"`, `"left"` | `Inner` and `Left` give the same rows in the same order. |
| `"right"` | Join the right table to the left one with `Left`. `Right` gives the same rows, but unmatched ones come last. |
| `"outer"` | `Full`, then sort by the key with nulls last, as pandas does. |
| `"left_anti"` | `Anti` |

```rust
use dataframe::{Column, JoinOptions, NamedJoin, Nulls, RecordBatch, SortKey};

let a = RecordBatch::new(vec![
    ("id".into(), Column::Int64(vec![Some(7), None, Some(2), Some(7)])),
    ("x".into(), Column::Int64(vec![Some(0), Some(1), Some(2), Some(3)])),
]).unwrap();
let b = RecordBatch::new(vec![
    ("id".into(), Column::Int64(vec![Some(7), Some(9), Some(7), None])),
    ("y".into(), Column::Int64(vec![Some(0), Some(1), Some(2), Some(3)])),
]).unwrap();
assert_eq!(a.join_on(&b, &["id"], NamedJoin::Full).unwrap().len(), 8);

let options = JoinOptions::new(NamedJoin::Full).nulls_equal(true);
let out = a.join_with(&b, &[("id", "id")], options).unwrap()
    .sort_by_many_with_nulls(&[(SortKey::Asc("id"), Nulls::Last)]).unwrap();
assert_eq!(out.int64("id").unwrap(), &[Some(2), Some(7), Some(7), Some(7), Some(7), Some(9), None]);
assert_eq!(out.int64("x").unwrap(), &[Some(2), Some(0), Some(0), Some(3), Some(3), None, Some(1)]);
assert_eq!(out.int64("y").unwrap(), &[None, Some(0), Some(2), Some(0), Some(2), Some(1), Some(3)]);
```

[A test](../tests/named_join.rt) holds these against the output of pandas
3.1.2. One difference stays: NaN keys match each other in pandas, and never
here. Turn them into nulls first if they mean a missing key.

## Limit duplicate expansion

A key repeated `m` times on the left and `n` times on the right produces
`m × n` matching pairs. The default ceiling is 16,777,216 output rows.
`JoinError::OutputLimit` stops expansion before gathering the columns.
Use semi or anti joins for membership tests.

If you are finished with both inputs, use `left.into_join_on(right, &keys, kind)`
or `left.into_join_with(right, &pairs, options)`. These calls move columns
already in output order. Borrowing the inputs leaves both available for
other queries and copies the result columns instead. Both paths check
whether matching keys are already in the same strictly increasing or
decreasing order. In that case they skip the index.

If the result only needs to be read, `join_view_on` and `join_view_with`
can borrow both tables for aligned keys. `is_borrowed()` distinguishes this
case from a gathered result. `into_batch()` copies borrowed columns and
moves owned ones.

The index covers the right table. Dense and regularly spaced integer
keys can use direct slots. Irregular sparse keys use a hash table. The result owns its columns, so
the row ceiling alone cannot bound the bytes in repeated strings.
For a dimension table shared by many left batches, use a
[file join](file-joins.md). To align times within each key, use a
[grouped as-of join](asof.md).
[Compare key distributions](../benches/series.md#named-joins).
