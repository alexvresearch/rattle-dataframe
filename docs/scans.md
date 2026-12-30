# Lazy file queries

[User guide](README.md) · [Scan API](../API.md#lazy-file-queries) · [Grouped reports](reports.md)

Use `Scan` to run named expressions on Parquet, Arrow IPC, CSV or JSON Lines. A plan
owns its operations. You can reuse it on another reader with compatible
columns. Each execution starts with fresh limits and [window history](windows.md).
[Selectors](selectors.md) resolve against the schema at each projection.

A scan owns its current batch. If a filter keeps every row, the scan
passes the batch through unchanged. If at least half survive, it compacts
the columns in place, including string and binary payloads. A smaller
result gets a new, right-sized allocation. Only `Some(true)` passes.
The borrowed `RecordBatch::filter_expr` method always leaves its input
available to the caller.

A [file join](file-joins.md) can add columns from a directory before
you group or filter the data. A [grouped as-of join](asof.md) can add
the latest value known at the time of each reading. Both reuse the
right table across batches and files.

## Reuse a difference

On main, compute each sale's margin, retain profitable sales and sum
their margins by team. The filter and the aggregate read the same
projected column.

```rust
use dataframe::{col, Agg, Column, Input, RecordBatch, Scan, Schema};
use dataframe::expr::lit_i64;

let sales = RecordBatch::new(vec![
    ("team".into(), Column::Int64(vec![Some(2), Some(1), Some(2), Some(1)])),
    ("price".into(), Column::Int64(vec![Some(9), None, Some(8), Some(2)])),
    ("cost".into(), Column::Int64(vec![Some(2), Some(3), Some(5), Some(6)])),
]).unwrap();
let schema = Schema::union(&[&sales]).unwrap();
let margin = col("price").sub(col("cost"));
let keep = margin.clone().gt(lit_i64(0));
let report = Scan::new().with_expr_filtered("margin", margin, keep)
    .group_by(&["team"], &[Agg::sum("margin", "profit")]).unwrap();
let out = report.collect_files(&schema, [Input::batch(sales)]).unwrap();
assert_eq!(out.int64("team").unwrap(), &[Some(2)]);
assert_eq!(out.int64("profit").unwrap(), &[Some(10)]);
```

Use this when two parts of a query supply expressions independently.
The projection must subtract two named columns. The predicate must
start with that same subtraction in the same order, and the output name
must differ from both inputs. Otherwise the scan runs the original
predicate against the updated batch, just like `with_expr` followed by
`filter`. You can also name the result directly with `col("margin")`.

Each batch finishes the projection before evaluating the predicate.
A later limit cannot hide an overflow in that projection. A missing
margin fails the positive test. The scan keeps no values between batches
for reuse. This local substitution adds no SQL pushdown or Parquet range.

## Inspect a Parquet query

On `main`, find the first two readings from station IDs 20 through 29. The file has
two row groups and three columns. Only the second group can contain a
match. The query needs `id` to test the range, even though the result
contains just `temp`.

```rust
use dataframe::{Column, RecordBatch, Scan, col, parquet};
use dataframe::expr::lit_i64;
use std::io::Cursor;

let readings = RecordBatch::new(vec![
    ("id".into(), Column::Int64(vec![Some(10), Some(12), Some(20), Some(24), Some(32)])),
    ("temp".into(), Column::Int32(vec![Some(9), Some(8), Some(3), Some(5), Some(7)])),
    ("note".into(), Column::Utf8(vec![None; 5])),
]).unwrap();
let groups = [readings.slice(0, 2), readings.slice(2, 3)];
let mut file = Cursor::new(parquet::write_file(&groups).unwrap());

let query = Scan::new()
    .filter(col("id").ge(lit_i64(20)).and(col("id").lt(lit_i64(30))))
    .select(&["temp"])
    .limit(2);
let plan = query.explain_parquet(&mut file).unwrap();
println!("{}", plan);
assert_eq!(plan.candidate_groups, vec![1]);

let batches = query.collect_parquet(&mut file).unwrap();
assert_eq!(batches[0].int32("temp").unwrap(), &[Some(3), Some(5)]);
```

```text
Parquet read ["id", "temp"]
  range id 20..=29
  candidate groups [1]
  limits [2]
  output ["temp"]
```

`explain_parquet` reads the footer. Group numbers start at zero. Missing
statistics can leave extra groups in the plan. Every candidate still goes
through the row filters. A limit can stop the reader before it visits the
last candidate.

Leading comparisons between one `Int32` or `Int64` column and matching
integer literals can prune groups. The planner intersects consecutive
bounds on the same column. It also recognizes two direct comparisons
joined by `and` or `or` in a single filter. Either operand can put the
literal first. With `and`, both bounds must hold. With `or`, one range
covers both alternatives. For example, checking for IDs 20 or 32
can read a group containing only ID 24. The row filter removes it.

A calculation, projection, unsupported predicate or limit ends the
search. The planner never uses just one side of a compound filter.
Both sides evaluate eagerly, so doing so could hide a division by zero.

The planner relies on truthful producer statistics. A group with only
null keys cannot match. Otherwise, absent bounds or an unrecognized
column order leave the group eligible. Malformed metadata can still
fail planning, including reversed bounds when the reader checks them.
The reader validates chunk locations even for skipped groups. It skips
payload decoding and checksum checks in those groups and in unselected
columns. Within a candidate group it reads each selected chunk in full.

## Process results as they arrive

Here the CSV reader converts two input rows at a time. A missing temperature
fails the filter. The limit counts **matching rows across all batches**.
Moving `limit(2)` before the filter would return just one reading.

```rust
use dataframe::{Scan, col};
use dataframe::csv::CsvType;
use dataframe::expr::lit_i32;

let schema = [("site", CsvType::Utf8), ("temp", CsvType::Int32)];
let mut data = &b"site,temp\nPier,\nHill,7\nBay,9\nPark,12\n"[..];
let mut collected = Vec::new();
let count = Scan::new()
    .filter(col("temp").gt(lit_i32(5)))
    .limit(2)
    .select(&["site"])
    .visit_csv(&mut data, &schema, 2, |batch| {
        collected.extend_from_slice(batch.utf8("site").unwrap());
        true
    }).unwrap();
assert_eq!(count, 2);
assert_eq!(collected, vec![Some("Hill".to_string()), Some("Bay".to_string())]);
```

Use `visit_arrow_stream` for an IPC stream, `visit_arrow_file` for a
seekable IPC file, `visit_parquet` for Parquet or `visit_jsonl` with a
[JSON Lines schema](jsonl.md). Return `false` to stop.
A visitor receives only nonempty results. A collect call retains all
output batches. For a single summary, [group the scan](reports.md) instead.

Arrow, CSV and JSON Lines decode whole batches before applying operations. Parquet
can skip columns and entire row groups, but still decodes selected chunks
of the final group. An unread tail can contain errors. Use a complete
[reader pass](reading.md) when validating a file.
