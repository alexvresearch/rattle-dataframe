# Dates and timestamps

[User guide](README.md) · [Temporal API](../API.md#dates-and-timestamps) · [Arrow and Parquet](columnar.md)

Use a date for a calendar day and a timestamp for a reading with a time of
day. A timestamp needs both a tick unit and a choice of clock. Use
`TimeZone::Utc` when the input identifies an instant, or `TimeZone::Naive`
when the input is a local clock reading without an offset.

## Group events by month

These two readings are five minutes apart on either side of midnight UTC.
The first device shows March 1, but its reading belongs to February in UTC.

```rust
use dataframe::{col, Column, RecordBatch, TimeUnit, TimeZone};
use dataframe::temporal::{CalendarUnit, parse_date, parse_timestamp};

let unit = TimeUnit::Millisecond;
let zone = TimeZone::Utc;
let first = parse_timestamp("2024-03-01T00:58:00+01:00", unit, zone).unwrap();
let second = parse_timestamp("2024-03-01T00:03:00Z", unit, zone).unwrap();
let events = RecordBatch::new(vec![
    ("when".to_string(), Column::Timestamp(unit, zone, vec![Some(first), Some(second)])),
    ("trips".to_string(), Column::Int32(vec![Some(8), Some(3)])),
]).unwrap();

let month = col("when").bucket(CalendarUnit::Month);
let totals = events.with_expr("month".to_string(), &month).unwrap()
    .group_sum("month", "trips").unwrap();
let feb = parse_date("2024-02-01").unwrap() as i64;
let mar = parse_date("2024-03-01").unwrap() as i64;
assert_eq!(totals.int64("month").unwrap(), &[Some(feb), Some(mar)]);
assert_eq!(totals.int64("trips").unwrap(), &[Some(8), Some(3)]);
```

Calendar keys are signed 64-bit counts of **days** since 1970-01-01,
even for a nanosecond timestamp. Each key identifies the first day of the
period. Weeks start on Monday and quarters start in January, April, July
and October. A null input yields a null key. Use
[fixed-width windows](statistics.md) for intervals measured in ticks.

## Filter a date column

Use a typed literal to compare dates. The integer `-1` represents
1969-12-31 in a Date32 column. An ordinary integer column has no date unit.

```rust
use dataframe::{col, Column, RecordBatch};
use dataframe::expr::lit_date32;
use dataframe::temporal::{date_parts, parse_date};

let days = RecordBatch::new(vec![
    ("day".to_string(), Column::Date32(vec![Some(-1), Some(0), None])),
]).unwrap();
let epoch = lit_date32(parse_date("1970-01-01").unwrap());
let earlier = days.filter_expr(&col("day").lt(epoch)).unwrap();
assert_eq!(date_parts(earlier.date32("day").unwrap()[0].unwrap()), (1969, 12, 31));
```

For typed rows use `date_bucket` or `timestamp_bucket` in a key selector.
The timestamp function rounds down, so the tick immediately before the
epoch falls on December 31.

## Convert a named zone

Keep the UTC column as the event identifier. Two instants an hour
apart can show the same local time when clocks move back. Use
[`temporal::convert_zone`](../API.md#convert-a-timestamp-column)
to add a local display column with `with_column`.

To say where the instants should be shown, keep the name in the
column's type. No tick changes.

```rust
use dataframe::{Column, TimeUnit, TimeZone, ZoneName};
use dataframe::temporal::with_zone;

let utc = Column::Timestamp(TimeUnit::Second, TimeZone::Utc, vec![Some(1793511000), None]);
let york = TimeZone::Named(ZoneName::new("America/New_York").unwrap());
let shown = with_zone(&utc, york).unwrap();
assert_eq!(shown, Column::Timestamp(TimeUnit::Second, york, vec![Some(1793511000), None]));
```

`with_zone` refuses a local reading. Use `convert_zone` with
`TimeZone::Named(name)` as its target and a policy for repeated and
skipped readings.

The [New York example](../examples/timezones/main.rt) uses an optional
local checkout of [Time Zones](https://github.com/alexvresearch/rattle-timezones)
with `Instant::from_ticks` and `LocalTime::from_ticks`. Run from the
DataFrame repository root.

```sh
sh examples/timezones/run.sh /path/to/rattle-timezones
```

On November 1, 2026, both 05:30 UTC and 06:30 UTC display as 01:30
in New York. The example preserves a 123-nanosecond fraction in both
readings. In the reverse direction `Choice::Only` rejects repeated
or skipped readings. `Earliest` and `Latest` select the first and last
instants of a repeated reading. For a gap they move the clock reading
forward and backward, respectively, by the size of the gap. The
example uses `Only` to reject 02:30 on March 8. Out-of-range ticks
produce a row error. The original UTC column remains available even
when a local reading cannot identify a unique instant.

## Group UTC events by local day

For each input batch, call
[`local_buckets`](../API.md#local-calendar-keys) on the original UTC
column with `CalendarUnit::Day` or `CalendarUnit::Month`. Add the
result with `with_column`. Use that field alone or alongside a site
or device key in one `GroupReport`. Feed all batches to the same
report before calling `finish`. Missing timestamps group under a
null key. Only observed groups appear.

The [New York example](../examples/timezones/main.rt) reads two
Parquet files. Both occurrences of 01:00 on November 1 share one
local day even though the events arrive from different files.
With one event per UTC hour the example checks these totals.

| Local period | First instant in UTC | First excluded instant in UTC | Events |
| --- | --- | --- | ---: |
| March 8, 2026 | March 8 at 05:00 | March 9 at 04:00 | 23 |
| November 1, 2026 | November 1 at 04:00 | November 2 at 05:00 | 25 |
| February 2024 | February 1 at 05:00 | March 1 at 05:00 | 696 |

Local calendar keys identify dates. Keep the UTC timestamps for
elapsed-time calculations and [fixed-width windows](time-windows.md).

## Resample with empty periods

On main, [`calendar_grid`](../API.md#calendar-grid-unreleased) supplies
the local dates for a report even when an entire month has no readings.
For example, request February through April with
`calendar_grid(feb_1, may_1, CalendarUnit::Month, 3)` using dates from
`parse_date`. The keys are February 1, March 1 and April 1. The cursor
is May 1.

1. Finish the grouped report above with a site and a local period key.
   If no files yielded batches, first update the report with a typed empty batch.
2. Build a request batch with one copy of the grid per requested site.
   Repeat each site label for the length of its grid. The limit applies
   to one grid, so budget for the number of sites as well.
3. Call `totals.reindex(&requests, &["site", "local_start"])`. The result
   follows request order. Missing groups have null aggregates, including
   counts. Add a null key explicitly to include a missing-timestamp group.

The grid selects whole periods. If the report must exclude events outside
a partial first or last period, filter those events before grouping.
The [two-file test](../tests/calendar_grid.rt) checks that an empty day
stays visible beside a day with 23 or 25 hourly readings.

## Preserve precision across formats

| Column | Arrow IPC | Parquet |
| --- | --- | --- |
| `Date32` | Date with day precision | INT32 with DATE |
| `Timestamp` | Seconds, milliseconds, microseconds or nanoseconds | INT64 with TIMESTAMP in milliseconds, microseconds or nanoseconds |
| Zone | No zone, UTC or a name | Local clock or UTC-adjusted instant, with a name in the embedded Arrow schema |

A numeric offset in a string is applied during parsing. The UTC value
retains the instant, and the original offset is discarded. The column stores
the [name of a zone](../API.md#names-of-zones) and no daylight-saving rules.
Parquet stores only an adjustment flag. If the file also carries an embedded
Arrow schema, the reader checks that it agrees with the Parquet annotations
and takes the names of zones from it. The writer adds that schema when a
column names a zone. PyArrow reads and writes the same note.

A writer can [coerce timestamps on write](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.write_table.html)
and preserve a finer unit in the embedded Arrow schema. The reader accepts
nanoseconds stored as microseconds or milliseconds, and microseconds
stored as milliseconds. The result uses the unit and signed ticks from
the Parquet column. Discarded precision cannot be recovered.

Parquet writes reject seconds. Choose a supported unit at ingestion if you
plan to write Parquet. Date64, INT96 and zone names beyond 40 visible ASCII characters are unsupported.

See the [Arrow schema](https://github.com/apache/arrow/blob/main/format/Schema.fbs)
and [Parquet logical types](https://github.com/apache/parquet-format/blob/master/LogicalTypes.md#timestamp)
for the wire representations.
