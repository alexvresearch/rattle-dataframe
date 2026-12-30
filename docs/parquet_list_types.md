# Typed Parquet lists (main, unreleased)

Use `parquet::read_lists(bytes, field, element, max_pairs)` for a named
column containing nullable lists of nullable `DataType::Int64`,
`DataType::Float64` or `DataType::Utf8` elements. The file must declare
the requested element type. The reader returns a `NestedColumn` with
one list level and the corresponding flat `Column`.

```rust
use dataframe::{Column, DataType, NestedColumn, parquet};

let mut rows = NestedColumn::flat(Column::Utf8(vec![
    Some(String::from("α")), None, Some(String::new()),
]));
rows.wrap_list(vec![0, 0, 0, 3], vec![false, true, true]).unwrap();
let bytes = parquet::write_lists("labels", &rows, 5).unwrap();
let copy = parquet::read_lists(&bytes, "labels", DataType::Utf8, 5).unwrap();
assert_eq!(copy.flat_values(), rows.flat_values());
```

These rows are a missing list, an empty list and a list of three elements.
A missing or empty list consumes one repetition/definition pair. Every child
of a nonempty list consumes one pair, including a null child. Both calls
enforce the caller's pair limit and an upper bound of 8,388,608 pairs.
A null parent with a nonempty child range cannot retain that range in
Parquet. The writer rejects it with `InvalidPage`.

## Supported files

The reader accepts one nonempty row group of one or two adjacent LIST
columns with the standard three-level names `list` and `element`.
It checks both schemas, paths and chunk spans, then decodes only the
selected column. Use DataPageV2 with PLAIN or RLE_DICTIONARY values. The typed
reader accepts uncompressed pages or the flat reader's Snappy, Gzip,
Zstd and LZ4_RAW codecs. On a data page, only the values can be compressed.
A page can opt out even in a compressed chunk. The reader checks the
stored page CRC, when present, before decompression.
Each data page starts a new list. A selected chunk can contain up to
16,384 data pages after an optional dictionary page. The data region
is limited to 128 MiB and the footer to 1 MiB. The selected chunk's
declared uncompressed size, including page headers and both level streams,
is independently limited to 128 MiB. Each page spends part of that
allowance before decoding. No unused bytes may remain at the end.

Both LIST annotations must be present. INT64 and DOUBLE leaves use
unannotated physical types. UTF-8 uses BYTE_ARRAY with both UTF8 and
STRING annotations. Each present string carries a four-byte little-endian
byte count. Invalid text returns `InvalidUtf8`.

The writer takes the element type from the flat column and emits one
column, one group and one uncompressed page. UTF-8 payloads including length prefixes
are limited to 95 MiB to leave room for levels and framing. Use a nonempty
field name of at most 4,096 UTF-8 bytes. Struct elements, deeper lists,
and zero-row inputs are outside this format.

The original `read_i64_lists` still requires uncompressed PLAIN INT64 leaves.
The original `write_i64_lists` still accepts optional vectors directly.

## Check exchange with PyArrow 27.0.0

Run from the repository root with that version in the Python environment.

```sh
python3 tests/parquet_lists_typed_reference.py
./run tests/parquet_lists_typed.rt > /tmp/typed-lists.txt
python3 tests/parquet_lists_typed_reference.py --check < /tmp/typed-lists.txt
```

The first command compares the embedded two-column fixture with fresh
PyArrow output. Each column contains two checksummed pages. The Rattle
test checks offsets, validity, values, limits and corrupt inputs. It
prints the two complete single-column files as decimal bytes. The last
command reads each file independently and checks the schema and rows.

## Project compressed labels

The [example](../examples/parquet_list_projection.rt) reads a Parquet file
from standard input, selects `labels` and counts missing and empty lists
separately. The PyArrow 27 fixture uses Snappy with two checksummed pages
per column. The second column has integer children.

```sh
python3 tests/parquet_lists_snappy_reference.py
./run tests/parquet_lists_snappy.rt
python3 tests/parquet_lists_snappy_reference.py --file | ./run examples/parquet_list_projection.rt
```

Expect `8 rows, 2 missing lists, 2 empty lists`. To create a similar
file with PyArrow, set `data_page_version="2.0"`, `use_dictionary=False`
and `compression="snappy"`. V1 data pages remain unsupported for LIST columns.

## Dictionary columns

With PyArrow, use `data_page_version="2.0"` and `use_dictionary=True`.
The typed reader accepts a single dictionary at the start of each
dictionary-encoded column chunk. The metadata must list PLAIN, RLE and
RLE_DICTIONARY. The reader checks the dictionary page against the first
data offset, decodes its entire body with the chunk codec and checks its
entry count against the column's pair count. Its header and body share
the 128 MiB raw allowance with all following data pages.

An RLE_DICTIONARY page consumes one index per present element. A null
child keeps its slot without consuming an index. Missing and empty lists
consume neither a child slot nor an index. The same dictionary applies
across pages. A later page may fall back to PLAIN. References outside
the dictionary fail with `InvalidPage`. The reader allows up to 128 MiB
of copied dictionary string bytes across the selected column, charging
each repeated reference before copying. This is separate from the raw
allowance and does not cover allocation overhead.

The [dictionary test](../tests/parquet_lists_dictionary.rt) reads a
checksummed Snappy file with UTF-8 and Int64 lists and an uncompressed
Float64 file. The latter has a page containing only missing values and
an empty list. Reproduce both inputs with PyArrow 27.0.0.

```sh
python3 tests/parquet_lists_dictionary_reference.py
./run tests/parquet_lists_dictionary.rt
```

## Exact decimal lists

Use the decimal entry points for amounts in minor units. The declared
precision must be 10–18 and the scale can range from zero to that precision.
Both the converted and logical DECIMAL annotations must match the requested
type, even when every child is null. Ordinary integer lists are rejected.
For two columns, both must share the declaration.

```rust
use dataframe::{DecimalColumn, DecimalType, NestedColumn, parquet};

let cents = DecimalType::new(18, 2).unwrap();
let mut fees = DecimalColumn::new(cents);
fees.push_units(Some(-125)).unwrap();
fees.push_units(None).unwrap();
let mut rows = NestedColumn::decimal(fees);
rows.wrap_list(vec![0, 2, 2, 2], vec![true, false, true]).unwrap();
let bytes = parquet::write_decimal_lists("fees", &rows, 4).unwrap();
let copy = parquet::read_decimal_lists(&bytes, "fees", cents, 4).unwrap();
assert_eq!(copy.decimal_values().unwrap().units(), &[Some(-125), None]);
```

The reader checks each decoded coefficient against the precision. It uses
the same pair, page and byte limits as typed lists. Conversion temporarily
holds the decoded INT64 column and the checked decimal result, including
their level arrays. The writer copies at most one nullable coefficient per
allowed pair before collecting levels. It writes a single PLAIN V2 page.
Neither direction rescales values or converts through floats or text.

With PyArrow 27.0.0, set `store_decimal_as_integer=True` and
`data_page_version="2.0"`. INT32 and byte-array decimals are unsupported.
The exchange test reads a Snappy dictionary across two pages and sends the
writer output to PyArrow for type and value checks.

```sh
python3 tests/parquet_lists_decimal_reference.py
./run tests/parquet_lists_decimal.rt | python3 tests/parquet_lists_decimal_reference.py --check
```

## Two list levels

Use `read_nested_lists(bytes, field, max_pairs)` for a nullable list of
nullable lists of nullable INT64 values. One row group may contain one or
two columns of this shape. Both column paths and chunk spans are checked.
Only the requested column's page bodies are read. The same V2 checksums,
dictionary, codec and size checks apply as for typed lists.

```rust
use dataframe::{Column, NestedColumn, parquet};

// The four rows are null, [], [null, [], [-2, null]], and [[1]].
let mut rows = NestedColumn::flat(Column::Int64(vec![Some(-2), None, Some(1)]));
rows.wrap_list(vec![0, 0, 0, 2, 3], vec![false, true, true, true]).unwrap();
rows.wrap_list(vec![0, 0, 0, 3, 4], vec![false, true, true, true]).unwrap();
let bytes = parquet::write_nested_lists("groups", &rows, 7).unwrap();
let copy = parquet::read_nested_lists(&bytes, "groups", 7).unwrap();
assert_eq!(copy.levels()[1].offsets(), &[0usize, 0, 0, 3, 4]);
assert_eq!(copy.flat_values(), rows.flat_values());
```

A missing or empty list at either level costs one pair. Each scalar slot,
including a null, costs one pair. Level 0 in the returned column is the
inner list. The reader temporarily holds two additional `u32` level
streams, each bounded by the number of pairs in the current page. The
writer emits one uncompressed PLAIN V2 page. It rejects a null list with
a nonempty span at either level because a null marker cannot encode the
hidden children.

The [exchange test](../tests/parquet_lists_layers.rt) projects two columns
from PyArrow 27.0.0, one PLAIN and one dictionary encoded, then writes the
second for PyArrow to read.

```sh
python3 tests/parquet_lists_layers_reference.py
./run tests/parquet_lists_layers.rt | python3 tests/parquet_lists_layers_reference.py --check
```
