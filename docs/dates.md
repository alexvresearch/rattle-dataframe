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

## Preserve precision across formats

| Column | Arrow IPC | Parquet |
| --- | --- | --- |
| `Date32` | Date with day precision | INT32 with DATE |
| `Timestamp` | Seconds, milliseconds, microseconds or nanoseconds | INT64 with TIMESTAMP in milliseconds, microseconds or nanoseconds |
| Zone | No zone or UTC | Local clock or UTC-adjusted instant |

A numeric offset in a string is applied during parsing. The UTC value
retains the instant, and the original offset is discarded. There are no
named-zone or daylight-saving rules. Parquet stores only an adjustment
flag. If the file also carries an embedded Arrow schema, the reader checks
that its zone agrees with the Parquet annotations.

A writer can [coerce timestamps on write](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.write_table.html)
and preserve a finer unit in the embedded Arrow schema. The reader accepts
nanoseconds stored as microseconds or milliseconds, and microseconds
stored as milliseconds. The result uses the unit and signed ticks from
the Parquet column. Discarded precision cannot be recovered.

Parquet writes reject seconds. Choose a supported unit at ingestion if you
plan to write Parquet. Date64, INT96 and other zone labels are unsupported.

See the [Arrow schema](https://github.com/apache/arrow/blob/main/format/Schema.fbs)
and [Parquet logical types](https://github.com/apache/parquet-format/blob/master/LogicalTypes.md#timestamp)
for the wire representations.
