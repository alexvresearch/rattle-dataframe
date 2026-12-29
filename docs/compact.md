# Compact nullable columns

[User guide](README.md) · [API reference](../API.md#compact-nullable-columns) · [Reading in batches](reading.md)

Use `CompactBatch` to keep fixed-width values in memory for later queries.
It stores the values separately from a validity bitmap. A nullable column
of one million `Int64` values uses 8,000,000 value bytes and up to 125,000
validity bytes in a single batch. A Boolean column uses at most 250,000
bytes for both bitmaps. These figures exclude names, allocation slack,
temporary storage and the process itself.

## Read, filter and calculate

A compact reader returns one batch per IPC batch or Parquet row group.
For Parquet, select only fixed-width columns to skip text or binary fields.
Compact IPC requires every field to be supported.
In this example the mask drops the missing reading and the two retained
values sum to 15 before scaling.

```rust
use dataframe::{Column, RecordBatch, col, parquet};
use dataframe::expr::lit_i64;
use std::io::Cursor;

let rows = RecordBatch::new(vec![
    ("region".into(), Column::Utf8(vec![Some("west".into()), None, None, None])),
    ("v".into(), Column::Int64(vec![Some(7), None, Some(-2), Some(8)])),
]).unwrap();
let mut file = Cursor::new(parquet::write_file(&[rows]).unwrap());
let groups = parquet::read_compact_columns(&mut file, &["v"]).unwrap();
let v = groups[0].column("v").unwrap();
assert_eq!(v.int64(1).unwrap(), None);
assert_eq!(v.buffer_bytes(), 33);
let positive = groups[0].filter_expr(&col("v").gt(lit_i64(0))).unwrap();
let doubled = positive.eval(&col("v").mul(lit_i64(2))).unwrap();
assert_eq!(doubled.sum_i64().unwrap(), Some(30));
```

Use `with_expr` to append or replace a named column. Packed arithmetic,
casts and comparisons preserve the [expression error rules](expressions.md).
A null predicate drops the row. Expressions with text literals or
[Boolean combinations](expressions.md#combine-conditions) using `and` or
`or` may expand their referenced columns and the first column for the row
count. Results must have a supported fixed-width type.

## Interchange with record batches

```rust
use dataframe::{Column, CompactBatch, RecordBatch, arrow};
use std::io::Cursor;

let batch = RecordBatch::new(vec![
    ("ok".into(), Column::Boolean(vec![Some(true), None, Some(false)])),
]).unwrap();
let bytes = arrow::write_file(&[batch.clone()]).unwrap();
let first = arrow::read_compact_file(&mut Cursor::new(&bytes)).unwrap();
assert_eq!(first[0], CompactBatch::pack(&batch).unwrap());
assert_eq!(first[0].buffer_bytes(), 2);
let second = arrow::read_compact_file_reusing(&mut Cursor::new(&bytes), first).unwrap();
assert_eq!(second[0].to_batch(), batch);
```

- `arrow::read_compact_file` and `arrow::read_compact_stream` accept plain,
  LZ4 and Zstandard batches without dictionary encoding. Their `_reusing` variants
  consume a previous result and can overwrite its storage. They still
  read the new input and validate it.
- `parquet::read_compact` and `parquet::read_compact_columns` expand
  definition levels and supported dictionaries into fixed-width buffers.
  Both retain the complete selected output. For one-pass summaries or
  early stopping, use [batch visitors](reading.md).
- `CompactBatch::pack` and `to_batch` copy data. Use `to_batch` for joins,
  grouped scans or existing writers. For a single column, `unpack_into`
  can reuse a destination vector of the same logical type.

## Supply buffers directly

```rust
use dataframe::{CompactColumn, DataType, Value};

let valid = vec![0b0000_0101];
let flags = vec![0b0000_0011];
let ok = CompactColumn::from_buffers(DataType::Boolean, 3, valid, flags).unwrap();
assert_eq!(ok.get(0).unwrap(), Some(Value::Boolean(true)));
assert_eq!(ok.get(1).unwrap(), None);
assert_eq!(ok.get(2).unwrap(), Some(Value::Boolean(false)));

let (validity, values) = ok.into_buffers();
assert_eq!(validity, vec![0b0000_0101]);
assert_eq!(values, vec![0b0000_0011]);
```

The least significant bit represents row zero in each byte. One validity
bit means present. An empty validity vector means every row is present.
Numeric values are little-endian, with a slot even for each null.
Unused high bits and null payloads do not affect logical equality.
The constructor checks exact buffer lengths. `into_buffers` transfers
ownership of the validity and value vectors in that order.
