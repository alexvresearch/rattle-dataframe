# Reading in batches

[User guide](README.md) · [Reader reference and limits](../API.md#bounded-reads)

Use a visitor to process a large input without keeping the entire file or
every decoded row. Each callback owns one batch. Return `true` to continue
or `false` to stop. The result counts delivered batches, including the one
that stopped the reader.

| Input | Function | Required reader | Delivery unit |
| --- | --- | --- | --- |
| CSV | `csv::visit_with` | `Read` | Up to a chosen number of typed rows |
| CSV | `csv::visit_batches` | `Read` | One named batch with a declared [column schema](../API.md#typed-csv-batches) |
| [JSON Lines](jsonl.md) | `jsonl::visit_batches` | `Read` | One batch of typed, flat records |
| Arrow IPC stream | `arrow::visit_stream` | `Read` | One record batch |
| Arrow IPC file | `arrow::visit_file` | `Read + Seek` | One indexed record batch |
| Parquet | `parquet::visit_file` or `visit_columns` | `Read + Seek` | One row group |

For named filters, projections and row limits, use a [lazy file query](scans.md).
A [grouped report](reports.md) can accumulate several reductions in one pass.

Use a file handle for a file on disk. The examples use small in-memory
inputs so the same code runs without fixture files.

## Stop after the first CSV block

```rust
use dataframe::csv;

let mut input = &b"station,trips\n7,15\n2,6\n7,4\n"[..];
let mut total = 0i64;
let blocks = csv::visit_with(&mut input, 2,
    |fields| fields[1].parse::<i64>().map_err(|_| "invalid count"),
    |rows| {
        for n in rows.rows() { total += *n; }
        false
    }).unwrap();
assert_eq!((blocks, total), (1, 21));
```

The header is validated once. A quoted newline belongs to the current
record. The reader may buffer up to 8 KiB past a stopping point, so a
subsequent read on the same handle need not start at the next record.
Use [typed CSV parsing](csv.md) when you already have the entire string
and need every row in a single table.

## Produce a monthly report from standard input

The [monthly report](../examples/monthly.rt) reads CSV in blocks of 1,024
records. Supply a header followed by three columns in the order shown.
Timestamps must include a UTC offset or `Z`. Volumes and hours must be
integers, with positive hours.

```sh
printf 'time,litres,hours\n2024-03-01T00:58:00+01:00,25,2\n2024-03-01T00:03:00Z,60,3\n' | ./run examples/monthly.rt
```

```text
month,litres
2024-02,25
2024-03,60
```

The report keeps readings of at least 10 litres per hour and totals their
volumes by UTC month. It reduces each block with [named expressions](expressions.md),
then keeps one checked `i64` total per month. A total outside that range
fails the report. Integer division keeps the positive threshold exact, even
for volumes beyond the precision of `Float64`. Only the completed report is printed.
The first timestamp falls in February after applying the offset.

## Reduce an Arrow stream

```rust
use dataframe::{arrow, Column, RecordBatch};

let batch = |n| RecordBatch::new(vec![
    ("trips".to_string(), Column::Int64(vec![Some(n), None])),
]).unwrap();
let bytes = arrow::write_stream(&[batch(7), batch(4)]).unwrap();
let mut input = bytes.as_slice();
let mut trips = 0i64;
let batches = arrow::visit_stream(&mut input, |b| {
    for n in b.int64("trips").unwrap() { trips += n.unwrap_or(0); }
    true
}).unwrap();
assert_eq!((batches, trips), (2, 11));
```

A stream reads messages in sequence. An IPC file visitor reads the footer
and loads dictionaries before delivering records, because a dictionary
can appear after a batch that uses it.

## Skip Parquet groups and columns

```rust
use dataframe::{parquet, Column, RecordBatch};
use std::io::Cursor;

let group = |hour, trips| RecordBatch::new(vec![
    ("hour".to_string(), Column::Int32(vec![Some(hour)])),
    ("trips".to_string(), Column::Int64(vec![Some(trips)])),
]).unwrap();
let file = parquet::write_file(&[group(6, 12), group(14, 25)]).unwrap();
let mut input = Cursor::new(file);
let mut total = 0i64;
let groups = parquet::visit_columns_i32_range(
    &mut input, &["trips"], "hour", 6, 9,
    |b| {
        assert_eq!(b.columns().len(), 1);
        for n in b.int64("trips").unwrap() { total += n.unwrap_or(0); }
        true
    },
).unwrap();
assert_eq!((groups, total), (1, 12));
```

A range selects **candidate groups** from the producer's statistics.
If a group spans both sides of the boundary, include the hour column and
apply a [row filter](expressions.md) before summing. Missing bounds keep
a group. See [Parquet projection](columnar.md#decode-only-the-requested-columns).

## Memory and failure behavior

Readers retain metadata, buffers for decoding, any active dictionaries
and a block, batch or row group. The largest unit and the schema affect
memory use. Keep only your accumulator between callbacks. Saving every
batch in a vector retains the full result.

A reader can fail after earlier callbacks have run. Those side effects
remain. To publish a result only on success, wait for the reader to return
`Ok` before using your accumulator. An early stop leaves later records
and skipped page checksums unexamined. Indexed readers still validate
file metadata before the first callback.

## Read integer pairs by key

Use `parquet::visit_filtered_i64` to fetch readings by time
without retaining the whole file. Both column names must identify distinct
`Int64` fields. This example keeps timestamps 10 through 12, including a
missing measurement at time 12.

```rust
use dataframe::{Column, RecordBatch, parquet};
use std::io::Cursor;

let readings = RecordBatch::new(vec![
    ("time".into(), Column::Int64(vec![Some(9), Some(10), None, Some(12)])),
    ("watts".into(), Column::Int64(vec![Some(19), Some(21), Some(28), None])),
]).unwrap();
let mut file = Cursor::new(parquet::write_file(&[readings]).unwrap());
let count = parquet::visit_filtered_i64(&mut file, "time", 10, 12, "watts", |rows| {
    assert_eq!(rows, vec![(10, Some(21)), (12, None)]);
    true
}).unwrap();
assert_eq!(count, 1);
```

The visitor receives matching pairs in input order, one vector per group
with matches. Return `false` to stop. The count includes the last callback.
A later error leaves earlier callbacks in effect.

The public contract covers reversed bounds and limits the returned count
to 16,384 on success. The code enforces a callback limit, but the proof
does not track calls. The [visitor tests](../tests/parquet_selective.rt)
check the pairs, their order and early stopping.

The reader decodes every key in a visited group. It uses these positions
directly, so key and payload page boundaries can differ. It does not use
statistics or page indexes. On required uncompressed PLAIN V1 integer
payloads, a 64-byte header probe can rule out the rest of a page. The
reader checks page sizes and row counts and decodes retained pages with
the usual checksum checks. Errors in omitted bytes, including checksum
failures, can go unnoticed. Read the whole file to check every page.

Optional payloads like the example above use the ordinary chunk decoder,
as do compressed and dictionary chunks. If a header does not fit the probe,
the layout is unsupported by this optimization or the chunk needs more
than 16,384 probes, the reader can reread the whole payload chunk. Keep
the file unchanged during the visit. The extra seeks can cost more than
a full read when most rows match.
