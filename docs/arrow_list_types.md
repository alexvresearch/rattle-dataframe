# Nullable lists in Arrow IPC

Use the list APIs for one nullable field with nullable Int64, Float64 or
Utf8 items. Both the stream and file formats carry a single uncompressed
V5 record batch. The reader returns a `NestedColumn`. It keeps the parent
offsets, parent validity and physical child values separately.

## Store a series of tags

The three rows below are a list containing a string and a null, a missing
list and an empty list. Both of the last two rows consume zero child values.

```rust
use dataframe::{Column, DataType, NestedColumn};
use dataframe::arrow::{read_list_file, write_list_file};

let mut tags = NestedColumn::flat(Column::Utf8(vec![Some("café".into()), None]));
tags.wrap_list(vec![0, 2, 2, 2], vec![true, false, true]).unwrap();
let bytes = write_list_file(&tags, "tags", "item", 4096).unwrap();
let copy = read_list_file(&bytes, "tags", "item", DataType::Utf8).unwrap();
assert_eq!(copy.levels()[0].range(0).unwrap(), Some((0, 2)));
assert_eq!(copy.levels()[0].range(1).unwrap(), None);
assert_eq!(copy.levels()[0].range(2).unwrap(), Some((2, 2)));
```

For streams use `write_list_stream` and `read_list_stream` with the same
arguments. To read a list of measurements, pass `DataType::Float64`. The
writer infers the item type from the flat column, even when it is empty.
The `read_list_i64_*` and `write_list_i64_*` functions still require Int64.

The two names must match the parent and child declarations exactly. A
missing list may hide a nonempty range. Inspect `levels()[0].range(row)`
before using `flat_values()`. A missing parent preserves hidden child
slots, while a null child has no defined payload.

## Limits and errors

* Each parent consumes two cells and each child one. The 16,777,216-cell
  budget charges at least one row at each level. Files and both writers
  limit the combined names to 1 MiB. Parent offsets and the total number
  of written UTF-8 bytes must fit signed 32-bit offsets.
* The final writer argument caps the encoded size, including padding,
  end marker and file footer when present. Equality passes. A larger
  result returns `arrow::Error::LimitExceeded`. The check happens **after**
  constructing the bytes. Bound input sizes separately to limit peak memory.
* Both readers validate the schema, buffer ranges, null counts and child
  offsets. Files also check the footer schema and record block. A wrong
  declaration gives `ListIpcError::Schema`. A short Float64 value buffer or
  invalid UTF-8 offsets give `ListIpcError::Items(Error::InvalidBuffer)`.
  Invalid bytes in a present string give `Items(Error::InvalidUtf8)`.
  Null string slots skip text decoding. Fixed-width buffers may include padding.
* Float64 uses little-endian IEEE 754 bits. Signed zero, subnormals,
  infinities and NaNs remain distinct from missing entries. The
  [exchange test](../tests/list_ipc_typed.rt) compares bit patterns,
  including the payload of a quiet NaN.

## Check both directions

With PyArrow 27.0.0 installed, run these commands from the repository root.

```sh
./run tests/list_ipc_typed.rt > typed.log
python3 tests/list_ipc_typed_reference.py typed.log
```

The Rattle test reads four independent fixtures and prints four complete
messages or files. The Python check regenerates the source fixtures and
opens the Rattle output with PyArrow. Use `--emit` to print the fixture
declarations alone.
