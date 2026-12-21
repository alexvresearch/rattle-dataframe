# Grouped as-of joins

[User guide](README.md) · [API reference](../API.md#grouped-as-of-joins) · [Time windows](time-windows.md)

An as-of join adds one observation from the right table to each left
row. Use it to find the calibration in effect when a sensor took a
reading. A calibration on another sensor never qualifies.

## Match the last known value

The readings alternate between sensors. Each sensor has its own clock.
At tick 13 sensor 1 has two updates at tick 12, so the later update wins.
The final reading is too far from any calibration.

```rust
use dataframe::{AsOfStrategy, Column, RecordBatch, Scan, Input, Schema};

let readings = RecordBatch::new(vec![
    ("sensor".into(), Column::Int64(vec![Some(1), Some(2), Some(1), Some(2)])),
    ("tick".into(), Column::Int64(vec![Some(10), Some(3), Some(13), Some(8)])),
]).unwrap();
let calibration = RecordBatch::new(vec![
    ("sensor".into(), Column::Int64(vec![Some(1), Some(2), Some(1), Some(1)])),
    ("tick".into(), Column::Int64(vec![Some(8), Some(3), Some(12), Some(12)])),
    ("offset".into(), Column::Int64(vec![Some(4), Some(3), Some(1), Some(2)])),
]).unwrap();
let direction = AsOfStrategy::Backward;
let joined = readings.asof_join_by(&calibration, &["sensor"], "tick", direction, Some(2)).unwrap();
assert_eq!(joined.int64("offset").unwrap(), &[Some(4), Some(3), Some(2), None]);

let plan = Scan::new().asof_join_by(calibration, &["sensor"], "tick", direction, Some(2)).unwrap();
let schema = Schema::union(&[&readings]).unwrap();
let files = [Input::batch(readings.slice(0, 2)), Input::batch(readings.slice(2, 2))];
let parts = plan.collect_files(&schema, files).unwrap();
assert_eq!(parts[1].int64("offset").unwrap(), &[Some(2), None]);
```

## Choose a direction

| Strategy | Eligible right rows | Tie rule |
| --- | --- | --- |
| `Backward` | Time at or before the left time | Last eligible row |
| `Forward` | Time at or after the left time | First eligible row |
| `Nearest` | Smallest absolute distance | Prefer backward on equal distances, including the last exact match |

A tolerance of `Some(2)` includes distances of zero, one and two.
`Some(0)` permits only exact matches and `None` imposes no bound.
Tolerance is in days for `Date32`, in the declared time unit for
`Timestamp` and in integer ticks for `Int32` and `Int64`.

## Ordering and missing values

Both sides must be nondecreasing within each key, including across
input boundaries. The order of different keys is unrestricted. Pass
`&[]` for one global timeline. The key list may include multiple
non-floating columns. Text and categorical labels compare by value.
A null in any key prevents a match. A null clock is an error, even on
a row with a null key. The clock types, units and zones must agree.

The output keeps every left row in order. The result keeps the left clock
and keys, omitting their right counterparts. Other right columns are nullable, with `_right` for
name conflicts. A second conflict returns an error.

For manual batching, build `GroupAsOf::new` and call `update` in input
order. A clone shares the right index and takes a snapshot of the
current cursor positions. After a failed update, start with a fresh
cursor. A `Scan` starts fresh on every execution. The right input stays
in memory. The cursor also tracks the last timestamp of unseen keys so
that ordering errors are reported even for unmatched rows.
