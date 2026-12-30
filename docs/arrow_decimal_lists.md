# Store exact amounts in Arrow IPC

Use a single nullable list with nullable Decimal64 items. For example, an
order can contain a price and a null, be missing, or contain an empty list.
The scale belongs to the column and survives an empty or all-null batch.

```rust
use dataframe::{DecimalColumn, DecimalType, NestedColumn};
use dataframe::arrow::{read_decimal_list_file, write_decimal_list_file};

let ty = DecimalType::new(6, 2).unwrap();
let mut prices = DecimalColumn::new(ty);
prices.push_units(Some(1295)).unwrap(); // 12.95
prices.push_units(None).unwrap();
let mut orders = NestedColumn::decimal(prices);
orders.wrap_list(vec![0, 2, 2, 2], vec![true, false, true]).unwrap();

let file = write_decimal_list_file(&orders, "orders", "amount", 4096).unwrap();
let copy = read_decimal_list_file(&file, "orders", "amount", ty).unwrap();
assert_eq!(copy.levels()[0].range(1).unwrap(), None);
assert_eq!(copy.levels()[0].range(2).unwrap(), Some((2, 2)));
let amounts = copy.decimal_values().unwrap();
assert_eq!(amounts.dtype(), ty);
assert_eq!(amounts.units(), &[Some(1295), None]);
```

For streams use `write_decimal_list_stream` and `read_decimal_list_stream`
with the same arguments. The writer checks the inclusive byte limit after
assembly. Use PyArrow's `pa.list_(pa.field("amount", pa.decimal64(6, 2)))`
for this child declaration. Readers require the declared names, precision
(1–18), scale (0–precision), and explicit 64-bit storage in every schema.
An omitted width means Decimal128. A mismatch returns `ListIpcError::Schema`.

A missing list may cover stored coefficients. The reader checks all present
coefficients, including these hidden ones, through `push_units`. An amount
outside the declared precision returns `ListIpcError::Items(Error::InvalidBuffer)`.
Follow the list's `range` before using physical units. Remove sensitive
values before writing, since a null list preserves them.

This API takes one uncompressed little-endian V5 batch with 32-bit list
offsets and no dictionaries. It shares the [single-list limits](arrow_list_types.md)
and leaves the flat column and Int64 APIs unchanged. To check exchange in
both directions with PyArrow 27.0.0, run the following from the project root.

```sh
./run tests/decimal_ipc.rt > decimal.log
python3 tests/decimal_ipc_reference.py decimal.log
```
