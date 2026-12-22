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

Available on `main` after v0.1.1. If you match every variant of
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
