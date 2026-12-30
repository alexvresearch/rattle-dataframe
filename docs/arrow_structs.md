# Nullable structs in Arrow IPC

A row of measurements can be absent even when the underlying arrays still
contain values. A different row can be present but have no recorded values
in any field. Keep the parent bitmap separate from the field arrays to
preserve both cases.

The [executable example](../tests/struct_ipc.rt) stores a sensor identifier,
a tag and a measurement in that order. Read a file with the expected parent
name and an ordered `Schema`. The corresponding stream functions accept the
same arguments.

```rust
use dataframe::{Column, DataType, NestedColumn, RecordBatch, Schema};
use dataframe::arrow::{read_struct_file, write_struct_file};

let fields = RecordBatch::new(vec![
    ("id".into(), Column::Int64(vec![Some(99), None])),
    ("tag".into(), Column::Utf8(vec![Some("hidden".into()), None])),
    ("value".into(), Column::Float64(vec![Some(-4.5), None])),
]).unwrap();
let sample = NestedColumn::structure(fields, vec![false, true]).unwrap();
let file = write_struct_file(&sample, "sample", 4096).unwrap();

let expected = Schema::new(&[
    ("id", DataType::Int64), ("tag", DataType::Utf8), ("value", DataType::Float64),
]).unwrap();
let restored = read_struct_file(&file, "sample", &expected).unwrap();
let (fields, present) = restored.struct_values().unwrap();
assert_eq!(present, &[false, true]);
assert_eq!(fields.float64("value").unwrap(), &[Some(-4.5), None]);
```

For logical row access, check `present[row]` before reading any child.
The first row above is missing. The second row is present and all its
children are null. The writer retains physical child values such as
`-4.5` under missing parents. Remove sensitive values before sharing
a batch if a null parent should also erase its children.

## Accepted input

* One little-endian Arrow IPC V5 stream or file containing one nullable
  struct field, one uncompressed record batch and the end marker.
* One to 65,535 nullable children of type Int64, Utf8 or Float64, in the
  declared order. Types can repeat. The combined parent and child names
  occupy at most 1 MiB. Files check both schemas and the record index.
* The parent and each child cost one cell per row, with a minimum of one
  row per field. The combined budget is 16,777,216 cells. The UTF-8
  writer checks the signed 32-bit offsets of each string column.
* `write_struct_stream` and `write_struct_file` infer the field names and
  types from the checked batch. The final argument caps the encoded byte
  length, including framing. The writer checks it after building the
  output in memory. Limit input size separately to bound peak memory.

The reader reports `arrow::Error`. Wrong field order or names give
`SchemaMismatch`. Invalid node lengths give `InvalidMetadata`. Buffer
overlap, short values and bitmap counts that contradict the nodes give
`InvalidBuffer`. Invalid text in a present child gives `InvalidUtf8`,
including when the parent is absent. Dictionaries, compression, custom
metadata, nested children and additional batches are outside this subset.

## Check both directions

```sh
./run tests/struct_ipc.rt > struct.log
python3 tests/struct_ipc_reference.py struct.log
```

The Python check uses PyArrow 27.0.0. It regenerates both embedded inputs
and reads both Rattle outputs. It compares the logical rows, each child
array, the parent bitmap and the floating-point bits. The reference script
accepts the test log on stdin as well. Pass `--emit` to print the two input
fixtures alone.
