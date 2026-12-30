# Arrow and Parquet

[DataFrames for Rattle](README.md) · [API reference](../API.md#typed-columns)

A bike counter records hourly trips and air temperature. Turn the readings into nullable columns, check the totals, and save the data as Parquet. Then read just the row groups that could contain the hours you need.

## Keep missing readings distinct from zero

At 6 a.m. the counter recorded no trips. At 8 a.m. it failed to report. Use `Some(0)` for the first reading and `None` for the second.

```rust
use dataframe::{Column, RecordBatch};

let readings = DataFrame::new(vec![
    (6i32, Some(0i32), Some(10.5f32)),
    (7, Some(8), None),
    (8, None, Some(11.5)),
]);
let batch = RecordBatch::new(vec![
    ("hour".to_string(), Column::from(readings.select(|r| Some(r.0)))),
    ("trips".to_string(), Column::from(readings.select(|r| r.1))),
    ("celsius".to_string(), Column::from(readings.select(|r| r.2))),
]).unwrap();

let hours = batch.int32("hour").unwrap();
let trips = batch.int32("trips").unwrap();
let temps = batch.float32("celsius").unwrap();
let restored = batch.to_frame(|i| (hours[i].unwrap(), trips[i], temps[i]));
assert_eq!(restored.rows(), readings.rows());
```

The typed accessors borrow the columns. Only `hour` is safe to unwrap here because every input row supplied an hour.

## Summarize the approved readings

Use the review column as a mask. Only `Some(true)` keeps a row. Each summary skips missing values in its own column.

```rust
use dataframe::{Column, RecordBatch};

let batch = RecordBatch::new(vec![
    ("trips".to_string(), Column::Int32(vec![Some(0), Some(8), None, Some(3), Some(6)])),
    ("celsius".to_string(), Column::Float32(vec![Some(10.5), None, Some(11.5), None, None])),
    ("approved".to_string(), Column::Boolean(vec![Some(true), Some(true), Some(true), Some(false), None])),
]).unwrap();

let kept = batch.filter(batch.boolean("approved").unwrap()).unwrap();
assert_eq!(kept.len(), 3);
let trips = kept.describe_i32("trips").unwrap().unwrap();
let temps = kept.describe_f32("celsius").unwrap().unwrap();
assert_eq!((trips.count, trips.sum, trips.mean), (2, 8, 4.0));
assert_eq!((temps.count, temps.mean), (2, 11.0));
```

The zero counts toward the average. If a column has no readings, its summary returns `Ok(None)`.

## Clean and combine batches

A gap in a counter reading can mean the device failed to report. A gap in
the station name can mean the row continues the previous station. Apply
a different rule to each field. Here the second batch begins with a blank
station, so concatenate the batches before filling the name.

```rust
use dataframe::{Column, RecordBatch};

let first = RecordBatch::new(vec![
    ("site".to_string(), Column::Utf8(vec![Some("Pier".to_string())])),
    ("trips".to_string(), Column::Int32(vec![Some(4)])),
]).unwrap();
let second = RecordBatch::new(vec![
    ("site".to_string(), Column::Utf8(vec![None, Some("Hill".to_string())])),
    ("trips".to_string(), Column::Int32(vec![Some(0), None])),
]).unwrap();
let batch = first.concat(second).unwrap();
assert_eq!(batch.null_counts(), vec![("site", 1), ("trips", 1)]);
let sites = batch.column("site").unwrap().forward_fill();
let clean = batch.with_column("site".to_string(), sites).unwrap()
    .rename("site", "station".to_string()).unwrap()
    .drop_nulls(&["trips"]).unwrap();
let latest = clean.take(&[1, 0]).unwrap();
assert_eq!(latest.int32("trips").unwrap(), &[Some(0), Some(4)]);
assert_eq!(latest.utf8("station").unwrap()[0].as_deref(), Some("Pier"));
```

This assumes consecutive records belong to the last named site. If the
source interleaves unrelated devices, fill each device separately.
Use [null masks](../API.md#editing-batches-and-handling-nulls) when you
need to inspect the rows that would be dropped.

## Convert an Arrow IPC stream to Parquet

Send a week of hourly station labels through an LZ4-compressed Arrow IPC stream. Read the batches and write a Parquet file with Snappy compression and page checksums.

```rust
use dataframe::{arrow, parquet, Column, RecordBatch};

let batch = RecordBatch::new(vec![
    ("station".to_string(), Column::Utf8(vec![Some("Riverside".to_string()); 168])),
]).unwrap();
let stream = arrow::write_stream_with_compression(&[batch], arrow::Compression::Lz4).unwrap();
let batches = arrow::read_stream(&stream).unwrap();
let options = parquet::WriteOptions {
    version: parquet::DataPageVersion::V2,
    compression: parquet::Compression::Snappy,
    checksum: true,
};
let file = parquet::write_file_with_options(&batches, options).unwrap();
let restored = parquet::read_file(&file).unwrap();
assert_eq!(restored, batches);
assert_eq!(restored[0].len(), 168);
```

Parquet stores this repeated label once in a dictionary and writes an index for each row. Both readers expand dictionary values into ordinary columns. For Arrow IPC files, use `arrow::read_file` and `arrow::write_file` as in the [file converter](../examples/convert.rt).

## Move exact fees between formats

Available on `main` only. Declare precision 18 and scale 2 when reading
[JSON Lines](jsonl_list_types.md#exact-decimal-lists). The first fee is
one cent above 2⁵³ cents. It stays exact throughout the round trip.

```rust
use dataframe::{arrow, jsonl, parquet, DecimalType};

let cents = DecimalType::new(18, 2).unwrap();
let input = b"{\"fees\":[90071992547409.93,null,-1.2]}\n{}\n{\"fees\":[]}\n";
let rows = jsonl::read_decimal_lists(input, "fees", cents, 3, 3).unwrap();
let ipc = arrow::write_decimal_list_file(&rows, "fees", "amount", 4096).unwrap();
let fees = arrow::read_decimal_list_file(&ipc, "fees", "amount", cents).unwrap();

assert_eq!(parquet::write_decimal_lists("fees", &fees, 4), Err(parquet::Error::Limit));
let file = parquet::write_decimal_lists("fees", &fees, 5).unwrap();
let copy = parquet::read_decimal_lists(&file, "fees", cents, 5).unwrap();
let amounts = copy.decimal_values().unwrap();
assert_eq!(amounts.dtype(), cents);
assert_eq!(amounts.units(), &[Some(9007199254740993), None, Some(-120)]);
let lists = &copy.levels()[0];
assert_eq!(lists.range(0).unwrap(), Some((0, 3)));
assert_eq!(lists.range(1).unwrap(), None);
assert_eq!(lists.range(2).unwrap(), Some((3, 3)));

let expected = b"{\"fees\":[90071992547409.93,null,-1.20]}\n{\"fees\":null}\n{\"fees\":[]}\n";
let output = jsonl::write_decimal_lists("fees", &copy, expected.len()).unwrap();
assert_eq!(output.as_slice(), &expected[..]);
```

The JSON reader counts three rows and three items, including the null
item. Parquet needs five level pairs because the missing list and the
empty list each add a marker. The Arrow and JSON output limits count
bytes. The JSON writer fills in the missing field with `null` and writes
two fractional digits.

This recipe uses one uncompressed [Arrow IPC batch](arrow_decimal_lists.md)
and one nullable list. The [Parquet decimal writer](parquet_list_types.md#exact-decimal-lists)
requires at least one row and precision 10–18.

## Read a list field from Arrow

For one nullable list of nullable 64-bit integers, give the reader the
parent name and the item name. For example, if a file declares
`samples: List<element: Int64>`, use
`arrow::read_list_i64_file(&file, "samples", "element")`. For a stream
use `arrow::read_list_i64_stream` with the same arguments.

The [file example](../tests/list_ipc_file.rt) preserves a child value
hidden by a null parent. Read `levels()[0].range(row)` before taking
a slice of the child values. A present empty list has equal start and
end offsets. A missing list gives `None` even if its offsets differ.
See [the IPC limits](../API.md#reading-a-list-column) before loading
the complete input.

## Write nullable integer lists

A station reports several samples per hour. A missing report, a report
with no samples and a report with a missing sample have different meanings.

```rust
use dataframe::parquet::write_i64_lists;

let reports = vec![
    Some(vec![Some(12), None, Some(-3)]),
    None,
    Some(vec![]),
    Some(vec![None]),
];
let file = write_i64_lists("samples", &reports, 6).unwrap();
assert!(file.starts_with(b"PAR1"));
```

Each child costs one level pair, including a null child. Null and empty
lists each cost one marker. The four rows above use six pairs and store
two physical integers. The writer returns `Error::Limit` before adding a
pair beyond `max_pairs` or 8,388,608, whichever comes first. Each pair
contributes four bytes of repetition and definition levels. A present
integer adds eight little-endian bytes. The writer buffers the streams,
page and output in memory, so peak memory exceeds the encoded page size.
Field names must contain 1 to 4,096 UTF-8 bytes. An empty name
returns `InvalidSchema`, an oversized name `Limit` and zero rows `InvalidPage`.

This writer emits one row group and one uncompressed DataPageV2 with
PLAIN values, RLE levels, and the three-level schema
`optional samples (LIST) / repeated list / optional int64 element`.
It omits dictionaries, statistics and checksums. The DataFrame batch
reader still expects flat columns. Read the complete file with a nested
Parquet reader such as PyArrow. To save the file from the Docker runner,
put the example in `fn main()` in `reports.rt`. Import `std::io::Write`
and replace the assertion with
`std::io::stdout().write_all(&file).unwrap();`. Run
`./run reports.rt > reports.parquet` on the host, then run Python in
that directory. The file survives when the container exits.

```python
import pyarrow.parquet as pq

table = pq.read_table("reports.parquet", columns=["samples"])
assert table["samples"].to_pylist() == [[12, None, -3], None, [], [None]]
```

The [page reader example](../examples/list_pages/) handles supplied V2
headers and bodies. For the whole-file interoperability check, run
`tests/parquet_lists.rt` with the test runner and
`python3 tests/parquet_lists_reference.py` with PyArrow 27.0.0. They share
the same byte fixture, including both signed 64-bit endpoints.

## Project a nullable list from Parquet

Use `parquet::read_i64_lists(bytes, field, max_pairs)` to project one named
LIST from a complete in-memory file. The result is a `NestedColumn`.
The same input can contain a second LIST, for example a sensor's flags.
Both columns must have distinct names and matching parent row counts.

```rust
use dataframe::parquet::{read_i64_lists, write_i64_lists};

let rows = [None, Some(vec![]), Some(vec![None, Some(-4)])];
let file = write_i64_lists("samples", &rows, 4).unwrap();
let samples = read_i64_lists(&file, "samples", 4).unwrap();
let level = &samples.levels()[0];
assert_eq!(level.range(0).unwrap(), None);
assert_eq!(level.range(1).unwrap(), Some((0, 0)));
assert_eq!(level.range(2).unwrap(), Some((0, 2)));
```

The reader accepts one nonempty row group with one or two columns in
schema order. Each column occupies one contiguous chunk of uncompressed
V2 pages with PLAIN values and hybrid RLE or bit-packed levels. Both LIST
annotations are required. The repeated group must be named `list`, and
its only child must be an optional unannotated INT64 named `element`.
Chunks must fill the bytes between the opening magic and footer exactly.
External chunks, dictionary pages, compression and encryption are unsupported.

The reader checks the schema, column paths, spans and group sizes before
opening the selected chunk. It skips the other column's contents. Each
selected page must begin a new row and contain at least one row. The
reader checks the CRC when present, both level lengths, row and null
counts, valid continuations and exact consumption of physical words.
Offsets continue across pages. The sum of the page row counts must
equal the group count, and the level pairs must exhaust the column's
declared value count.
A missing field returns `InvalidSchema`. The selected column is limited
to `min(max_pairs, 8_388_608)` level pairs across at most 16,384 pages.
Both level vectors are materialized one page at a time. The result stays
in memory. The data region is limited to 128 MiB
and the footer to 1 MiB. Compact Thrift parsing allows 4,096 values
in the footer and 1,024 in each page header.

For independent input examples run `python3 tests/parquet_list_read_reference.py`
with PyArrow 27.0.0. It regenerates the fixtures in
[`tests/parquet_list_read.rt`](../tests/parquet_list_read.rt), including
the two-column projection and a checksummed two-page column.

## Skip row groups outside the morning window

The Parquet writer puts each batch in a separate row group. Keep hours together so the reader can skip a whole group using its minimum and maximum.

```rust
use dataframe::{parquet, Column, RecordBatch};

let day = RecordBatch::new(vec![
    ("hour".to_string(), Column::Int32(vec![Some(6), Some(7), Some(8), Some(9), Some(10), Some(11)])),
    ("trips".to_string(), Column::Int32(vec![Some(0), Some(8), None, Some(3), Some(6), Some(9)])),
]).unwrap();
let file = parquet::write_file(&[day.slice(0, 3), day.slice(3, 3)]).unwrap();
let groups = parquet::read_i32_range(&file, "hour", 7, 8).unwrap();
assert_eq!(groups.len(), 1);
let hours = groups[0].int32("hour").unwrap();
assert_eq!(hours, &[Some(6), Some(7), Some(8)]);

let mask: Vec<Option<bool>> = hours.iter().map(|h| h.map(|t| t >= 7 && t <= 8)).collect();
let morning = groups[0].filter(&mask).unwrap();
assert_eq!(morning.int32("trips").unwrap(), &[Some(8), None]);
```

The range includes both endpoints. The first group still contains 6 a.m., so apply the mask to get the exact rows. Use `read_i64_range` for a 64-bit time column.

## Decode only the requested columns

Suppose a report needs the station labels for each candidate row group.
Use the hour statistics to eliminate groups, then decode only the labels.

```rust
use dataframe::{parquet, Column, RecordBatch};

let group = |h, name: &str| RecordBatch::new(vec![
    ("hour".to_string(), Column::Int32(vec![Some(h)])),
    ("station".to_string(), Column::Utf8(vec![Some(name.to_string())])),
]).unwrap();
let bytes = parquet::write_file(&[group(7, "Pier"), group(20, "Hill")]).unwrap();
let early = parquet::read_columns_i32_range(&bytes, &["station"], "hour", 6, 9).unwrap();
assert_eq!(early.len(), 1);
assert_eq!(early[0].columns().len(), 1);
assert_eq!(early[0].utf8("station").unwrap()[0].as_deref(), Some("Pier"));
```

A candidate group can include hours outside the range. Include `hour`
in the requested columns and filter rows if you need exact matches.
Use `parquet::read_columns` to select columns across every group.

## Convert a file on disk

The [converter](../examples/convert.rt) reads an Arrow IPC file and writes
Snappy-compressed Parquet. Give it a Parquet file to convert in the other
direction. Input files need at least one batch or row group, which may be empty.

```sh
./run examples/convert.rt < readings.arrow > readings.parquet
./run examples/convert.rt < readings.parquet > copy.arrow
```

Check the [Arrow IPC](../API.md#arrow-ipc) and [Parquet](../API.md#parquet)
format limits before converting data from another tool. This converter holds the complete
input in memory. For incremental access use [batch readers](reading.md).
See [dates and timestamps](dates.md) for unit and zone restrictions.
Nested columns are unsupported.

## Zstandard compression

Available from 0.2.0. If you match every variant of
`arrow::Compression` or `parquet::Compression`, add a `Zstd` arm.

The native readers detect Zstandard in Arrow IPC files, streams and
Parquet pages. The [taxi report](../examples/fieldwork/) reads the
original compressed files. No preprocessing or external codec is needed.

```rust
use dataframe::{Column, RecordBatch, arrow, parquet};

let batch = RecordBatch::new(vec![
    ("station".into(), Column::Int64((0..4096).map(|i| Some(i % 12)).collect())),
]).unwrap();
let rows = [batch];
let stream = arrow::write_stream_with_compression(&rows, arrow::Compression::Zstd).unwrap();
let batches = arrow::read_stream(&stream).unwrap();
let options = parquet::WriteOptions {
    version: parquet::DataPageVersion::V2,
    compression: parquet::Compression::Zstd,
    checksum: true,
};
let bytes = parquet::write_file_with_options(&batches, options).unwrap();
assert_eq!(parquet::read_file(&bytes).unwrap(), rows.to_vec());
```

[Arrow IPC](https://arrow.apache.org/docs/format/Columnar.html#compression)
compresses individual buffers. [Parquet](https://parquet.apache.org/docs/file-format/data-pages/compression/)
compresses page bodies. IPC and V2 data pages can store the values
uncompressed when a frame would take more space.

File dictionaries and compression dictionaries are separate features.
A dictionary-encoded Parquet column can use Zstandard. Frames that
require an external Zstandard dictionary are unsupported. The
[frame API](../API.md#zstandard-frames) describes the size limits.

[Continue to Formal verification](verification.md)
