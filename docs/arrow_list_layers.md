# Two nullable list levels in Arrow IPC

A sensor run can contain several sample windows. A window can be empty,
missing, or contain missing measurements. This example writes one run with
three windows, a missing run, and an empty run. The missing window covers
the stored value 98. The missing run covers a window containing 99.

```rust
use dataframe::{Column, DataType, NestedColumn};
use dataframe::arrow::{read_list2_file, write_list2_file, read_list2_stream, write_list2_stream};

let mut runs = NestedColumn::flat(Column::Int64(vec![Some(10), None, Some(98), Some(99)]));
runs.wrap_list(vec![0, 2, 3, 3, 4], vec![true, false, true, true]).unwrap();
runs.wrap_list(vec![0, 3, 4, 4], vec![true, false, true]).unwrap();

let file = write_list2_file(&runs, "runs", "windows", "sample", 4096).unwrap();
let copy = read_list2_file(&file, "runs", "windows", "sample", DataType::Int64).unwrap();
assert_eq!(copy.levels()[1].range(0).unwrap(), Some((0, 3)));
assert_eq!(copy.levels()[1].range(1).unwrap(), None);
assert_eq!(copy.levels()[1].range(2).unwrap(), Some((4, 4)));
assert_eq!(copy.levels()[0].range(1).unwrap(), None);
assert_eq!(copy.levels()[0].range(2).unwrap(), Some((3, 3)));

let stream = write_list2_stream(&copy, "runs", "windows", "sample", 4096).unwrap();
let again = read_list2_stream(&stream, "runs", "windows", "sample", DataType::Int64).unwrap();
assert_eq!(again.flat_values(), runs.flat_values());
```

Supply field names from the outside in. Build levels in the reverse order.
Follow `range` from level 1 to level 0 before reading a logical value.
`flat_values()` exposes physical scalars, including masked ones. **A null
parent does not redact its children.**

The four functions accept exactly two nullable List fields over nullable
Int64, Float64 or Utf8. For one level use the [single-list API](arrow_list_types.md).
The reader checks the three names, child types, and nullability in each
declaration. It accepts one little-endian uncompressed V5 record batch
with an end marker. A file must also index this batch in its footer.
Dictionary encoding, extra fields, custom field metadata, large offsets
and additional batches are outside this subset.

The names share a 1 MiB limit. The 16,777,216-cell budget charges three
cells per outer row, one per inner row and one per scalar, counting at
least one row at each level. Writers check the final encoded size against
the inclusive byte limit after assembly. The limit does not cap temporary
memory. Readers check the exact descriptor count, offset and bitmap
lengths, non-overlap and bounds. Each level must start at zero and end at
the physical child count. Only an empty array may omit its offset vector.
The final body span permits fewer than eight trailing padding bytes.

Readers return `ListIpcError`. `Parent` covers either list's buffers,
`Items` covers scalar decoding, and `Layout` covers invalid list ranges.
`Schema` and `Framing` identify declaration and message errors. Writers
return `arrow::Error`, including `UnsupportedType` for the wrong depth.

Run the exchange checks from the repository root with PyArrow 27.0.0.

```sh
./run tests/list_ipc_layers.rt > layers.log
python3 tests/list_ipc_layers_reference.py layers.log
```
