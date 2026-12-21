# Query multiple files

[User guide](README.md) · [API reference](../API.md#multi-file-scans) · [File queries](scans.md)

Declare the columns the query should see. Each input declares its own
physical layout. A scan reorders columns by name, fills missing fields
with typed nulls and carries one execution across the inputs.

## Combine two layouts

An older CSV has a count and a site number. A new JSON Lines feed adds
a quality flag and sends a narrower integer count. Only `count` has
permission to change numeric type.

```rust
use dataframe::{Agg, DataType, Input, Scan, Schema};
use dataframe::csv::CsvType;
use dataframe::jsonl::JsonType;

let schema = Schema::new(&[
    ("site", DataType::Int64), ("count", DataType::Int64),
    ("quality", DataType::Utf8),
]).unwrap().allow_numeric_cast("count").unwrap();
let mut old = &b"count,site\n12,4\n"[..];
let mut new = &b"{\"site\":4,\"count\":7,\"quality\":\"ok\"}\n"[..];
let files = [
    Input::csv(&mut old, &[("count", CsvType::Int64), ("site", CsvType::Int64)], 512),
    Input::jsonl(&mut new, &[("site", JsonType::Int64), ("count", JsonType::Int32),
        ("quality", JsonType::Utf8)], 512),
];
let totals = Scan::new().group_by(&["site"], &[
    Agg::sum("count", "total"), Agg::count("quality", "rated"),
]).unwrap().collect_files(&schema, files).unwrap();
assert_eq!(totals.int64("total").unwrap(), &[Some(19)]);
assert_eq!(totals.int64("rated").unwrap(), &[Some(1)]);
```

Undeclared input fields are errors, even if a later `select` drops them.
Explicit numeric casts use the [expression rules](expressions.md).
The scan checks the values in each reached batch before filtering.
The schema never changes in response to a later file.

## Align batches already in memory

`Schema::union` keeps the first appearance of each field. Shared names
must agree on type, including timestamp unit and zone. For a union of
declarations, use `Schema::union_schemas` and enable conversions on the result.

```rust
use dataframe::{Column, RecordBatch, Schema};
let first = RecordBatch::new(vec![("id".into(), Column::Int64(vec![Some(1)]))]).unwrap();
let later = RecordBatch::new(vec![("city".into(), Column::Utf8(vec![Some("Lima".into())]))]).unwrap();
let schema = Schema::union(&[&first, &later]).unwrap();
let aligned = schema.align(first).unwrap();
assert_eq!(aligned.utf8("city").unwrap(), &[None]);
```

## Open paths on demand

Pass an ordered iterator such as `paths.iter().map(|p| Input::parquet_path(p))`
to `visit_files`. Returning `false` or reaching a limit leaves subsequent
paths unopened. The visitor can publish earlier batches before a later
error. Use `collect_files` if the caller needs all results together.

A Parquet scan validates the file schema before reading selected column
chunks. It can synthesize entirely absent projections from row-group
heights and skip groups for leading integer filters. Files needing a
numeric conversion take the full decoding path so conversion failures
remain visible. CSV, JSON Lines and Arrow decode a batch before alignment.

The [station example](../examples/stations.rt) carries a five-minute
window from CSV into JSON Lines and probes [one directory index](file-joins.md) across both inputs.
