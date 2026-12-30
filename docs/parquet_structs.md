# Nullable records in Parquet

A missing sample and a sample with no reported measurements both have
null children. Use the parent validity returned by `struct_values()` to
tell them apart.

```rust
use dataframe::{Column, NestedColumn, RecordBatch};
use dataframe::parquet::{read_struct_columns, write_struct};

let fields = RecordBatch::new(vec![
    ("id".into(), Column::Int64(vec![Some(7), Some(99), None])),
    ("tag".into(), Column::Utf8(vec![Some("lake".into()), Some("hidden".into()), None])),
]).unwrap();
let samples = NestedColumn::structure(fields, vec![true, false, true]).unwrap();
let bytes = write_struct("sample", &samples, 9).unwrap();
let copy = read_struct_columns(&bytes, "sample", &["id"], 9).unwrap();
let (fields, valid) = copy.struct_values().unwrap();
assert_eq!(valid, &[true, false, true]);
assert_eq!(fields.int64("id").unwrap(), &[Some(7), None, None]);
```

Use `read_struct(&bytes, "sample", 9)` to read every child in file
order. Projection returns the requested children in caller order. Supply
distinct existing names. The reader decodes every sibling before projection
to check that their parent masks agree, even across page boundaries.

A Parquet definition level of 0 means a missing parent, 1 a missing child
of a present parent, and 2 a stored child. Only level 2 carries a scalar.
Consequently the hidden 99 and its tag disappear when written. The
[Arrow IPC record APIs](arrow_structs.md) can retain physical children
behind a null parent.

## Accepted files and limits

* One nonempty row group with one optional top-level group and 1–16
  optional Int64, Float64 or Utf8 children. Names occupy 1–4,096 UTF-8
  bytes. Repeated groups and deeper nesting are unsupported.
* Adjacent uncompressed PLAIN V2 chunks in schema order. The reader
  checks page lengths, levels, null counts, column paths and any supplied
  CRCs. The writer emits one checksummed page per child. Readers allow
  up to 16,384 pages per child. Dictionaries and page indexes are unsupported.
* Each row costs one parent cell and one per child. The example spends
  nine cells, including omitted and missing values. Both directions cap
  the caller's allowance at 8,388,608 cells. Page data including headers
  is limited to 128 MiB, and the footer to 1 MiB. The writer counts child
  names and UTF-8 values, including hidden strings, against a 32 MiB
  budget. The parent name has its own 4,096-byte limit.
* `Error::Limit` indicates an exceeded budget. Unknown projected names
  return `InvalidSchema`, and conflicting parent masks return `InvalidPage`.

With PyArrow 27.0.0, run the [exchange test](../tests/parquet_structs.rt)
from the repository root.

```sh
python3 tests/parquet_structs_reference.py
./run tests/parquet_structs.rt > records.log
python3 tests/parquet_structs_reference.py --check < records.log
```
