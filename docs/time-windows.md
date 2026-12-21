# Rolling and resampled time series

[User guide](README.md) · [API reference](../API.md#time-based-windows) · [Row windows](windows.md)

Use a trailing window for one answer per observation. Resample to get
one answer per occupied interval. Both accept interleaved groups and
carry state across batches. Times must be non-null and nondecreasing
within each group.

## A five-minute mean

Run `./run examples/stations.rt`. The [station query](../examples/stations.rt)
reads a CSV archive followed by a JSON Lines feed. The feed uses a UTC
offset. Parsing both columns as UTC places the observations on one clock.

| Station | UTC | Temperature | Trailing mean |
| --- | --- | ---: | ---: |
| Lima | 10:00 | 14 | 14 |
| Oslo | 10:02 | 8 | 8 |
| Lima | 10:03 | 18 | 16 |
| Oslo | 10:07 | 10 | 10 |

The default window excludes the lower endpoint. At 10:07, Oslo's 10:02
reading has just expired. A width of 300,000 means five minutes for a
millisecond column. Use the timestamp column's own unit for every width
and offset.

## Boundaries and ties

For a row at time `t` and width `w`, use `TimeWindow::closed` or
`Scan::time_window_closed` to choose the endpoints.

| `Closed` | Interval | Earlier rows tied at `t` |
| --- | --- | --- |
| `Right` | `(t-w, t]` | Included |
| `Both` | `[t-w, t]` | Included |
| `Left` | `[t-w, t)` | Excluded |
| `Neither` | `(t-w, t)` | Excluded |

Future rows never contribute to earlier answers, even with the same
timestamp. The example uses a single partition, specified by `&[]`.

```rust
use dataframe::{Agg, Closed, Column, RecordBatch, TimeUnit, TimeWindow, TimeZone};
let batch = RecordBatch::new(vec![
    ("t".into(), Column::Timestamp(TimeUnit::Millisecond, TimeZone::Utc,
        vec![Some(0), Some(0), Some(5)])),
    ("v".into(), Column::Int64(vec![Some(3), Some(7), Some(8)])),
]).unwrap();
let mut prior = TimeWindow::new(&[], "t", 5, &[Agg::sum("v", "prior")])
    .unwrap().closed(Closed::Left);
let rows = prior.update(batch).unwrap();
assert_eq!(rows.int64("prior").unwrap(), &[None, None, Some(10)]);
```

## Shift the interval grid

`Resample` divides time into left-closed bins. The first bin in this
example starts at −5 ms. An offset of 5 ms and a width of 10 ms give
boundaries at −5, 5, 15, 25 and so on, including before the epoch.
The empty bin starting at 5 is omitted.

```rust
use dataframe::{Agg, Column, RecordBatch, Resample, TimeUnit, TimeZone};
let batch = RecordBatch::new(vec![
    ("t".into(), Column::Timestamp(TimeUnit::Millisecond, TimeZone::Utc,
        vec![Some(-1), Some(0), Some(19)])),
    ("v".into(), Column::Int64(vec![Some(4), None, Some(9)])),
]).unwrap();
let mut bins = Resample::new(&[], "t", 10, &[
    Agg::size("rows"), Agg::count("v", "valid"),
]).unwrap().offset(5);
bins.update(&batch.slice(0, 1)).unwrap();
bins.update(&batch.slice(1, 2)).unwrap();
let out = bins.finish().unwrap();
assert_eq!(out.timestamp("t").unwrap().2, &[Some(-5), Some(15)]);
assert_eq!(out.int64("rows").unwrap(), &[Some(2), Some(1)]);
assert_eq!(out.int64("valid").unwrap(), &[Some(1), Some(1)]);
```

## Memory and order

A window keeps separate histories per partition and reduction. A narrow
time interval can still contain many events. Open right edges also keep
pending ties until time advances. An idle partition can retain its last
window. Resampling retains the results for all occupied bins until
`finish`, in first-encounter order across groups.

To use the same operations on [multiple files](files.md), call
`Scan::time_window` before a projection or finish the plan with
`Scan::resample`. File boundaries never sort the observations. A late
timestamp reports its zero-based row across batches at that operation.
