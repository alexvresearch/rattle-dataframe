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
duplicate field names are errors. These calls handle one list level.

The older `read_i64_lists` and `write_i64_lists` remain available and
handle the Int64 branch of the typed API. Run
`./run tests/jsonl_list_types.rt` for comparisons with the scalar encoder,
round trips and malformed inputs.

## Two list levels

For a nullable list of nullable lists, use the dedicated reader and writer.
The element types are the same as above.

```rust
use dataframe::DataType;
use dataframe::jsonl::{read_nested_lists, write_nested_lists};

let input = b"{}\n{\"x\":[null,[],[1,null]]}\n";
let lists = read_nested_lists(input, "x", DataType::Int64, 2, 3, 2).unwrap();
assert_eq!(lists.levels()[0].offsets(), &[0, 0, 0, 2]);
assert_eq!(lists.levels()[1].validity(), &[false, true]);
let bytes = write_nested_lists("x", &lists, 64).unwrap();
assert_eq!(bytes.as_slice(), &b"{\"x\":null}\n{\"x\":[null,[],[1,null]]}\n"[..]);
```

The three read limits count rows, inner lists and scalars over the entire
input. Each null counts at its own level. An empty list counts once and
adds no children. A missing field becomes a null outer list. On write,
both kinds of null list hide all physical descendants. Reading the bytes
back preserves the visible data and drops those hidden slots. The writer
accepts exactly two list levels. Its budget includes every LF. The same
1 MiB line limit applies in both directions.

`LayerError::Lists` identifies the first inner list over budget.
`LayerError::Inner` gives its zero-based list index and a `ListError`,
so an element error at line 2, list 1, item 3 locates `x[1][3]` on
the second line. `LayerError::Outer` covers object, row and total
output errors. Run `./run tests/jsonl_layers.rt` for the full example set.

## Exact decimal lists

Use a declared precision and scale for one nullable list of nullable
amounts. Keep this declaration with the data. JSON does not carry it.

```rust
use dataframe::DecimalType;
use dataframe::jsonl::{read_decimal_lists, write_decimal_lists};

let cents = DecimalType::new(18, 2).unwrap();
let input = b"{\"fees\":[90071992547409.93,null,-2.5]}\n";
let fees = read_decimal_lists(input, "fees", cents, 1, 3).unwrap();
let amounts = fees.decimal_values().unwrap();
assert_eq!(amounts.units(), &[Some(9007199254740993), None, Some(-250)]);
let bytes = write_decimal_lists("fees", &fees, 64).unwrap();
assert_eq!(bytes.as_slice(), &b"{\"fees\":[90071992547409.93,null,-2.50]}\n"[..]);
```

The reader takes unquoted numbers directly from the JSON text. A quoted
number, exponent, excess fractional digit or precision overflow gives
`ListError::Element` with the line, field and array index. Missing places
are padded with zeros. Negative zero becomes zero. Empty and all-null
inputs retain their declaration.

The same row, item, line and output limits apply as above. Missing fields
become null lists. Writing a null list with physical children returns
`ListError::Masked`. See [decimal list tests](../tests/jsonl_decimal_lists.rt).
