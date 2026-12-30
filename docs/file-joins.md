# Join a file query to a lookup table

[User guide](README.md) · [Scan API](../API.md#joining-a-file-query) · [Grouped as-of joins](asof.md)

Build a lookup from a directory once, then reuse it for every batch.
A join is an operation in the query, so you can filter its output, compute
a window or group by a column from the directory.

## Summarize observations by region

The CSV reader supplies one observation at a time. Both station 7 and
station 9 belong to the same region. Station 4 has no directory entry,
so the left join puts its reading in the null group.

```rust
use dataframe::{Agg, Column, NamedJoin, RecordBatch, Scan};
use dataframe::csv::CsvType;

let sites = RecordBatch::new(vec![
    ("site".into(), Column::Int64(vec![Some(7), Some(9)])),
    ("region".into(), Column::Utf8(vec![Some("west".into()), Some("west".into())])),
]).unwrap();
let plan = Scan::new().join_on(sites, &["site"], NamedJoin::Left).unwrap();
let report = plan.group_by(&["region"], &[Agg::sum("rain", "mm")]).unwrap();
let fields = [("site", CsvType::Int64), ("rain", CsvType::Int64)];
let mut data = &b"site,rain\n7,4\n4,1\n9,3\n"[..];
let out = report.collect_csv(&mut data, &fields, 1).unwrap();
assert_eq!(out.utf8("region").unwrap(), &[Some("west".to_string()), None]);
assert_eq!(out.int64("mm").unwrap(), &[Some(7), Some(1)]);
```

The same plan works with Parquet, IPC, JSON Lines or [multiple inputs](files.md).
For a complete CSV and JSON Lines example, run `./run examples/stations.rt`.

## Control duplicate expansion

One reading can match multiple entries. This query keeps the first
three matching pairs across two files, stopping midway through the
second reading. Running the plan again starts a new row count.

```rust
use dataframe::{Column, Input, JoinIndex, JoinOptions, NamedJoin, RecordBatch, Scan, Schema};

let devices = RecordBatch::new(vec![
    ("station".into(), Column::Int64(vec![Some(7), Some(7)])),
    ("device".into(), Column::Int64(vec![Some(12), Some(15)])),
]).unwrap();
let index = JoinIndex::new(devices, &[("site", "station")],
    JoinOptions::new(NamedJoin::Inner).max_output_rows(3)).unwrap();
let plan = Scan::new().join_index(index).limit(3).select(&["device"]);
let row = RecordBatch::new(vec![("site".into(), Column::Int64(vec![Some(7)]))]).unwrap();
let schema = Schema::union(&[&row]).unwrap();
let files = [Input::batch(row.clone()), Input::batch(row)];
let out = plan.collect_files(&schema, files).unwrap();
assert_eq!(out[0].int64("device").unwrap(), &[Some(12), Some(15)]);
assert_eq!(out[1].int64("device").unwrap(), &[Some(12)]);
```

- `limit(n)` immediately after the join stops expansion at the requested
  prefix. A filter between the two may need additional pairs.
- `max_output_rows(n)` is a safety check on the join itself, before
  later filters. Without the adjacent limit above, the fourth pair would
  fail in file 1 (zero-based). `collect_files` wraps
  `ScanError::Join(JoinError::OutputLimit(3))` in `ScanError::File`.
  A visitor can already have received successful earlier batches.
- `Inner` and `Left` preserve left order and then the order of matching
  directory rows. `Semi` and `Anti` test membership without expansion.
  For `Right` or `Full`, use [OuterJoin](#reconcile-deliveries) or an
  [eager join](named-joins.md).
- Each execution holds the right table and its index in memory.
  `visit_files` releases each result batch when the callback returns.
  `collect_files` retains them all. A row cap does not bound the bytes in
  repeated strings.

## Plan the read

A right column with the same name as a left payload gets a suffix. If
only the suffixed name is selected after a join, dropping the original
left column during planning could change that name. The scanner keeps
the left schema through the join. Put `select` before the join to narrow
a Parquet read explicitly. Include every left key in that selection.

When two queries use the same directory, clone the plan after adding
the join. The branches share the index and keep separate limits.
Use `join_with` for different key names, a custom suffix or null matching.
See [named joins](named-joins.md) for key equality rules.

## Reconcile deliveries

An order absent from the first delivery can arrive in the second.
Run `./run examples/outer_join.rt` to stream both CSV files and write
one JSON object per output row. The full join reports delivery 4 with
no order, matches orders 1 and 3, then emits order 2 with no delivery.
Use `Right` to omit deliveries without orders.

```rust
use dataframe::{Column, DataType, Input, JoinOptions, NamedJoin, OuterJoin, RecordBatch, Scan, Schema};

let orders = RecordBatch::new(vec![
    ("id".into(), Column::Int64(vec![Some(1), Some(2), Some(3)])),
]).unwrap();
let schema = Schema::new(&[("id", DataType::Int64)]).unwrap();
let delivery = |id| Input::batch(RecordBatch::new(vec![
    ("id".into(), Column::Int64(vec![Some(id)])),
]).unwrap());
let mut join = OuterJoin::new(schema.clone(), orders, &[("id", "id")],
    JoinOptions::new(NamedJoin::Full).max_output_rows(4)).unwrap();
let mut ids = Vec::new();
Scan::new().visit_files(&schema, [delivery(1), delivery(4), delivery(3)], |batch| {
    let rows = join.push(batch).unwrap();
    ids.extend_from_slice(rows.int64("id").unwrap());
    true
}).unwrap();
assert_eq!(ids, vec![Some(1), Some(4), Some(3)]);
let absent = join.finish().unwrap();
assert_eq!(absent.int64("id").unwrap(), &[Some(2)]);
```

Pass the schema of the batches **after** scan operations. Each push
checks exact field names, order and types. It emits pairs in left order,
then directory order within each match. Every duplicate directory row
has its own position. Null matching, key coalescing and suffixes follow
the [batch join rules](named-joins.md).

Call `finish` only after the entire intended input succeeds. It consumes
the state and emits the unmatched directory rows in directory order.
An empty scan emits the whole directory at finish. If a visitor stops
early, discard the state. A visitor returning `false` can still give an
`Ok` scan result, so record cancellation or the error in the visitor.

The state holds the directory, its index, one flag per directory row
and the schema. A push also needs the current batch, its output and
matched positions. Finish may build a list as long as the directory.
The output cap counts every emitted row, including the final batch.
A failed push leaves all flags and the budget unchanged. A failed finish
returns no tail. Earlier output may already have been written.
