# Read and write one nullable JSON Lines record field

On unreleased main, declare the parent name and the ordered child schema.
Each line holds one object. Missing parents and explicit nulls become
null records. An empty record is present, with nulls for every child.
Missing children of a present record also become nulls.

```rust
use dataframe::Column;
use dataframe::jsonl::{JsonType, read_structs, write_structs};

let schema = [("id", JsonType::Int64), ("name", JsonType::Utf8), ("price", JsonType::Float64)];
let input = b"{}\n{\"item\":{}}\n{\"item\":{\"price\":2.5,\"id\":7}}";
let items = read_structs(input, "item", &schema, 3).unwrap();
let (fields, present) = items.struct_values().unwrap();
assert_eq!(present, &[false, true, true]);
assert_eq!(fields.column("id"), Some(&Column::Int64(vec![None, None, Some(7)])));

let bytes = write_structs("item", &items, 256).unwrap();
let again = read_structs(&bytes, "item", &schema, 3).unwrap();
assert_eq!(again.struct_values(), items.struct_values());
```

The reader returns a standalone `NestedColumn`. The writer also accepts
`NestedColumn::structure(batch, validity)`. It emits every child of a
present record in batch order, including nulls. A non-null physical
child under a null parent would be lost in JSON. The writer rejects
that row with `StructError::Masked`, identifying the parent, first
hidden field in schema order and line.

Use a nonempty parent name and at least one child. Child names must
be nonempty and unique. Only nullable Int64, finite Float64 and Utf8
children are supported. Extra keys, repeated names, arrays and deeper
objects are rejected. `StructError::Json` reports an outer error.
`StructError::Child` pairs the parent name with the child error.
Syntax locations use one-based byte columns in the original line,
including the outer name. Lines start at one.

The reader fetches and validates each UTF-8 line before checking
`max_rows`, then parses that row. The writer checks each complete
line before charging `max_bytes`, including the final LF. Neither
function returns a partial result. Both enforce the one MiB JSON
line limit excluding LF or CRLF. The limits bound rows and encoded
output, not allocations for the schema, columns or line buffers.
