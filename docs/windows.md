# Grouped windows across batches

[User guide](README.md) · [Window reference](../API.md#grouped-windows) · [Grouped reports](reports.md)

Windows add values to each input row. A [grouped report](reports.md)
returns one row per group. Both use the full tuple of named keys,
including nulls, to identify a group.

## Track change within each route

The first and third rows belong to the same route and direction. The
second row belongs to another group. The lag for the third row is 60,
even when the first batch ends after row two.

```rust
use dataframe::{Column, GroupWindow, RecordBatch, Window};

let data = RecordBatch::new(vec![
    ("route".into(), Column::Utf8(vec![Some("A".into()), Some("B".into()), Some("A".into()), Some("A".into())])),
    ("direction".into(), Column::Int32(vec![Some(1); 4])),
    ("delay".into(), Column::Int64(vec![Some(60), Some(25), Some(180), Some(120)])),
]).unwrap();
let mut state = GroupWindow::new(&["route", "direction"], &[
    Window::lag("delay", 1, "previous"),
    Window::cumulative_sum("delay", "total"),
    Window::rolling_mean("delay", 2, "average"),
]).unwrap();
let first = state.update(data.slice(0, 2)).unwrap();
let next = state.update(data.slice(2, 2)).unwrap();
assert_eq!(first.int64("previous").unwrap(), &[None, None]);
assert_eq!(next.int64("previous").unwrap(), &[Some(60), Some(180)]);
assert_eq!(next.int64("total").unwrap(), &[Some(240), Some(360)]);
assert_eq!(next.float64("average").unwrap(), &[Some(120.0), Some(150.0)]);
```

Rows stay in input order. If the calculation depends on time, supply
records in time order within each group. A lag counts rows, including
nulls. A rolling mean uses the current row and up to `width - 1` earlier
rows from the group. It averages only present values. An all-null frame
produces null.

## Decide which rows enter the window

Place `filter` before `window` to exclude rows from the history. Place it
after `window` when a hidden row should still affect the next visible row.
The [file planner](scans.md) preserves that order. Each execution starts
with fresh history.

```rust
use dataframe::{Scan, Window, col};
use dataframe::csv::CsvType;
use dataframe::expr::lit_i64;

let mut csv = &b"route,d\nA,60\nB,25\nA,180\n"[..];
let schema = [("route", CsvType::Utf8), ("d", CsvType::Int64)];
let rows = Scan::new()
    .window(&["route"], &[Window::lag("d", 1, "prev")])
    .filter(col("d").gt(lit_i64(100)))
    .select(&["prev"])
    .collect_csv(&mut csv, &schema, 1).unwrap();
assert_eq!(rows[0].int64("prev").unwrap(), &[Some(60)]);
```

Each lag keeps up to its offset in prior values per group. Each rolling
mean keeps up to its width. Cumulative sums keep a running total. History
grows with the number of distinct groups and observed rows up to those
bounds. A new group for every input row can still exhaust memory. Use a
visitor to process output one batch at a time.

## Rank lap times within each heat

On `main` after 0.4.0, use [group ranks](../API.md#group-ranks-within-a-batch)
to assign race places or rank distinct lap times. A later lap can change an earlier
runner's rank. For laps split across files, use
[GroupRanks](../API.md#group-ranks-across-batches) with a total row
limit and finish after the last file. Run `./run examples/rank_stream.rt`
for a CSV example that averages a tie across files.

```rust
use dataframe::{Column, RecordBatch};

let laps = RecordBatch::new(vec![
    ("heat".into(), Column::Int32(vec![Some(1), Some(2), Some(1), Some(2), Some(1), Some(1)])),
    ("seconds".into(), Column::Int64(vec![Some(70), Some(91), Some(62), Some(72), Some(62), Some(85)])),
]).unwrap();
let place = laps.group_min_rank("heat", "seconds").unwrap();
let dense = laps.group_dense_rank("heat", "seconds").unwrap();
let average = laps.group_average_rank("heat", "seconds").unwrap();
assert_eq!(place, vec![3, 2, 1, 1, 1, 4]);
assert_eq!(dense, vec![2, 2, 1, 1, 1, 3]);
assert_eq!(average, vec![3.0, 2.0, 1.5, 1.0, 1.5, 4.0]);
```

In heat one, the two 62-second laps share first place. They occupy
positions one and two, so each has average rank 1.5. The 70-second lap takes
third place because two runners finished faster. It has the second
distinct time, so its dense rank is two. In heat two, 72 seconds wins.
The [complete program](../examples/heats.rt) prints all three ranks beside
each original lap. To exclude untimed laps, call
`drop_nulls(&["seconds"])` before ranking. Otherwise nulls occupy the first positions.
