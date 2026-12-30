# Read a column of nullable Int64 lists

This optional example starts **after** a file reader has selected the
column, checked its schema and encoding, and parsed the page headers.
It uses Compression to decode the page bodies, then builds a DataFrame
`NestedColumn` with one list level. Run from the DataFrame repository
with a local Compression checkout providing `V2Header` and `nested_i64`.

```sh
examples/list_pages/run.sh /path/to/rattle-compression
```

The two bodies in `fixture.rt` come from PyArrow 27.0.0. They represent
the following rows, one group of four per page.

```text
[[1, null, -3], null, [], [4]]
[[null], [4398046511104, -8], [], null]
```

The first page contributes four children. The second starts at offset 4
and ends at 7. A null list and an empty list both consume zero children.
Use `out.levels()[0].range(row)` to distinguish them. A list containing
one null consumes one child in `out.flat_values()`.

## Supply a column

Call `pages::plain_i64_lists` with the headers in row order, their
concatenated bodies without Thrift headers, the column codec, the
expected row count, and limits. The input must be PLAIN DataPageV2 of
an optional LIST with one repeated group and one optional INT64 element.
Each nonempty page starts a new row. The caller checks this physical
schema and encoding, byte ranges and any checksums before passing the
bodies. Dictionary pages, V1, encrypted pages, continuation of a row
from a previous page and other schemas are outside this interface.
This example does not parse files, project fields, or write Parquet.

`Limits` caps page count, rows, decoded bytes per page and in total,
and total level pairs. The last bound includes empty and null lists.
The caller owns the encoded bytes. The decoder works one page at a
time and the builder retains the output. A decoded-byte cap alone
cannot bound expanded lists. An error returns no partial column.
Page numbers in errors are zero-based.

## Reuse the assembly library

The standalone `//:list_pages` target in this directory depends on
DataFrame and the standard library. It accepts decoded levels without
depending on Compression. Start with `Lists::new(max_pairs)`, pass the
state through `page(rows, repetitions, definitions, values)` once per
page, then call `finish()`. All three slices have one item per pair.
A repetition of zero begins a row. A repetition of one continues a
nonempty list within this page.

| Definition | Meaning | Value | Child slots |
| --- | --- | --- | --- |
| 0 | Null list | None | 0 |
| 1 | Empty list | None | 0 |
| 2 | Null entry | None | 1 |
| 3 | Present entry | Some(i64) | 1 |

The assembly contracts describe the ordered fold, page boundaries,
budget consumption and final checked DataFrame layout. The executable
caller in `main.rt` and `pages.rt` exercises the Compression APIs and
compares every valid split of the sample rows.
