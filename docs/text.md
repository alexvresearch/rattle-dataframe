# Text and categorical columns

[User guide](README.md) · [Expression reference](../API.md#text-and-categories) · [Grouped reports](reports.md)

## Filter a nullable text column

Clean the station names before comparing them. Trimming removes leading
and trailing Unicode whitespace. The prefix test is literal and case
sensitive, so it follows the lowercase conversion.

```rust
use dataframe::{Column, RecordBatch, col};

let stations = RecordBatch::new(vec![
    ("site".into(), Column::Utf8(vec![
        Some("  NORTH Pier ".into()), None, Some("South".into()), Some("North Bay".into()),
    ])),
]).unwrap();
let name = col("site").trim().lowercase();
let north = stations.filter_expr(&name.clone().starts_with("north")).unwrap();
assert_eq!(north.len(), 2);
let pier = north.filter_expr(&name.contains("pier")).unwrap();
assert_eq!(pier.utf8("site").unwrap()[0].as_deref(), Some("  NORTH Pier "));
```

Filters preserve the original text. To store the cleaned values, use
`with_expr`. A null string gives a null predicate and the filter drops
that row. An empty string is a present value. It matches an empty pattern.

For patterns such as `^North.*Pier$`, use the optional
[bounded regular expression filter](../examples/regex/README.md) on main.
Compile once and pass the nullable mask to `RecordBatch::filter`.
The expression methods above keep their literal behavior.

## Reuse repeated labels

For a column with many rows and few unique labels, `categorize` stores
each distinct label once. The following code transforms each dictionary
entry once, then remaps the codes when two labels become identical.

```rust
use dataframe::{Column, RecordBatch, col};

let batch = RecordBatch::new(vec![
    ("line".into(), Column::Utf8(vec![
        Some(" East ".into()), Some("EAST".into()), None, Some("West".into()),
    ])),
]).unwrap().categorize("line").unwrap();
let clean = batch.with_expr("line".into(), &col("line").trim().lowercase()).unwrap();
let line = clean.categorical("line").unwrap();
assert_eq!(line.labels().join(" "), "east west");
assert_eq!(line.codes(), &[Some(0), Some(0), None, Some(1)]);
assert_eq!(line.get(3), Some("west"));
```

A code belongs to its dictionary. Code zero can identify a different
label in the next batch. Comparisons, concatenation and grouping match
labels across dictionaries. Arrow IPC and Parquet store the logical
strings. Readers return `Utf8` even for dictionary-encoded input. Use
`col("line").categorize()` in a [scan](scans.md) to build a local
dictionary for each batch.

## Count characters and bytes

```rust
use dataframe::{Column, RecordBatch, col};

let words = RecordBatch::new(vec![
    ("word".into(), Column::Utf8(vec![Some("é".into()), Some("e\u{301}".into()), None])),
]).unwrap();
assert_eq!(words.eval(&col("word").len_chars()).unwrap(), Column::Int64(vec![Some(1), Some(2), None]));
assert_eq!(words.eval(&col("word").len_bytes()).unwrap(), Column::Int64(vec![Some(2), Some(3), None]));
```

`len_chars` counts Unicode scalar values. A base letter and a combining
accent count separately. `len_bytes` counts UTF-8 bytes. Matching performs
no normalization, so those two spellings compare unequal. Case conversion
uses Unicode mappings without locale-specific rules and can change the
length of a string, as in `Straße` → `STRASSE`.
