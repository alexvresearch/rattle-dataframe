# Nullable arrays in JSON Lines

On main, use `jsonl::read_lists` to read one named array per object.
Choose `DataType::Utf8`, `DataType::Float64` or `DataType::Int64` for the
elements. The writer uses the actual type of the flat child column.

```rust
use dataframe::DataType;
use dataframe::jsonl::{read_lists, write_lists};

let source = b"{}\n{\"tags\":[]}\n{\"tags\":[\"red\",null,\"\"]}\n";
let tags = read_lists(source, "tags", DataType::Utf8, 3, 3).unwrap();
assert_eq!(tags.levels()[0].validity(), &[false, true, true]);
assert_eq!(tags.levels()[0].offsets(), &[0, 0, 0, 3]);
let bytes = write_lists("tags", &tags, 128).unwrap();
assert_eq!(bytes.as_slice(), &b"{\"tags\":null}\n{\"tags\":[]}\n{\"tags\":[\"red\",null,\"\"]}\n"[..]);
```

An omitted field and explicit null both produce a null parent. An empty
array is present and has no children. Null elements count against the
item limit. An empty string stays present. A null parent with stored
children fails with `ListError::Masked` because encoding would lose data.

The last two read arguments limit total rows and total elements across
the input. The write budget includes one LF after each object. Both
operations work in memory and return an error if a limit is exceeded.
Each line also has the scalar JSON Lines limit of 1 MiB before the
line break. These limits do not bound total allocation.

An incompatible element, overflowing float or nonfinite output gives
`ListError::Element` with a one-based line, field name and zero-based
array index. Quoted numbers stay strings. Malformed escapes, unescaped
controls and invalid JSON numbers follow the scalar syntax rules, with
one-based byte columns. Invalid UTF-8 identifies the line. Unknown and
duplicate field names are errors. Only one level is supported.

The older `read_i64_lists` and `write_i64_lists` remain available and
handle the Int64 branch of the typed API. Run
`./run tests/jsonl_list_types.rt` for comparisons with the scalar encoder,
round trips and malformed inputs.
