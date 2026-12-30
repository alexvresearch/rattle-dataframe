# Grouped reports across batches

[User guide](README.md) · [Report API](../API.md#grouped-reports) · [File queries](scans.md)

## Group in-memory batches

Run `./run examples/shipments.rt` on `main` after 0.4.0. The
[shipment example](../examples/shipments.rt) combines the morning and
afternoon dispatches in one report. The equivalent SQL is

```sql
SELECT depot, SUM(units) AS total, AVG(units) AS average,
       MIN(units) AS low, MAX(units) AS high,
       COUNT(units) AS measured, COUNT(*) AS shipments
FROM dispatches
WHERE shipped
GROUP BY depot
ORDER BY total DESC NULLS LAST, depot ASC
```

Pass the batches to `GroupReport::aggregate_batches` in arrival order.
The call borrows the slice and applies `Some(&col("shipped"))` to each
batch. A false or missing flag drops the row. Use `None` to skip filtering.
Then call `sort_by_many` on the result, with `SortKey::Desc("total")` and
`SortKey::Asc("depot")` to break ties.

| depot | total | average | low | high | measured | shipments |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 12 | 6 | 5 | 7 | 2 | 2 |
| 2 | 12 | 4 | 2 | 6 | 3 | 4 |
| 3 | null | null | null | null | 0 | 1 |

Depot 2 shipped 6 units in the morning. Its afternoon shipments had
4, 2 and an unknown number of units. The mean is `(6 + 4 + 2) / 3`.
`Agg::count` counts the three known quantities and `Agg::size` counts
all four shipments. Depot 3 had one shipment with no quantity.

## Share a calculated column

Run `./run tests/aggregate_expr.rt` on main. For batches with `team`,
`sales` and `cost` columns, compute each margin once. Use it to choose
rows and to calculate both the total and the smallest profit per team.

```rust
use dataframe::{Agg, Column, GroupReport, RecordBatch, col};
use dataframe::expr::lit_i64;

let batches = vec![RecordBatch::new(vec![
    ("team".into(), Column::Int64(vec![Some(2), Some(1), Some(2)])),
    ("sales".into(), Column::Int64(vec![Some(9), None, Some(8)])),
    ("cost".into(), Column::Int64(vec![Some(2), Some(3), Some(5)])),
]).unwrap()];
let margin = col("sales").sub(col("cost"));
let positive = col("net").gt(lit_i64(0));
let output = GroupReport::aggregate_expr_batches(
    batches, &["team"], &[Agg::sum("net", "profit"), Agg::min("net", "low")],
    "net", &margin, Some(&positive), 100,
).unwrap();
assert_eq!(output.int64("profit").unwrap(), &[Some(10)]);
assert_eq!(output.int64("low").unwrap(), &[Some(3)]);
```

The call takes ownership of the input vector. It projects one batch at
a time and shares the named result with the predicate, keys and aggregates.
A matching name replaces the old column. Repeating the arithmetic inside
the predicate evaluates it again. The input vector and group state still
occupy memory. The test compares three separately projected columns with
one shared column, including a group with only null margins.

[Measure grouped margin reuse](../benches/margin/README.md) with one
million rows. The benchmark compares separate calculations, a named
column with borrowed filtering and the consuming report. It checks
every group before reporting elapsed time and peak process memory.

The report checks the request first. Each projection finishes before the
predicate, so a late overflow in that batch can precede a predicate error.
Only true rows pass. Use `None` to retain nulls as well. The first 100
retained rows across all batches reach the report, in arrival order.
Later batches are skipped. A zero limit checks the first batch with no
rows, and an empty vector gives `NoBatches` for a valid request.
Use `usize::MAX` for the largest row budget.

This method runs locally on materialized batches. It sends no query to
a SQL source. A SQL caller can select the required source columns and
apply any earlier filters whose null and error behavior matches the
local plan. Moving a filter or limit ahead of the calculation can hide
an overflow. For Parquet, only [eligible leading comparisons](scans.md#inspect-a-parquet-query)
can prune row groups. A predicate on a calculated margin stays local.

## Sort the finished report

Ben's invoice arrives first. You want the final report in alphabetical
order, and only invoices of at least 250 cents count. Filter before
grouping, then sort the smaller table of totals.

The [invoice example](../examples/ordered.rt) uses four invoices in
arrival order.

| Customer | Cents |
| --- | ---: |
| Ben | 900 |
| Ada | 500 |
| Ada | 250 |
| Ben | 100 |

It keeps the first three rows. `GroupReport` produces Ben's total first
because the group arrived first. Calling
`report.finish().unwrap().sort_by("customer").unwrap()` puts Ada first.
Run `./run examples/ordered.rt` on `main` after 0.4.0.

```text
Ada  750
Ben  900
```

For the highest totals first, call
`report.finish().unwrap().sort_by_descending("total").unwrap()`.
Ben's 900 cents come before Ada's 750. Missing totals come last.

With multiple batches, sort once after the last update.
[Batch sorting](../API.md#sorting-a-batch) preserves the report's order
within each tie.

## Break ties with another column

The [ranking example](../examples/ranked.rt) reads invoices in batches of
two. Ada's invoices for 200 and 300 cents fall in separate batches. Her
total ties Zoe's 500 cents. Zoe appeared first, but alphabetical order
puts Ada first within that tie.

Import `dataframe::SortKey` and call
`totals.sort_by_many(&[SortKey::Desc("total"), SortKey::Asc("customer")])`.
This gives the order of `ORDER BY total DESC, customer ASC`. Run
`./run examples/ranked.rt` on `main` after 0.4.0.

```text
Ben  900
Ada  500
Zoe  500
```

## Choose where nulls go

Run `./run examples/tickets.rt` on `main` after 0.4.0. The
[ticket queue](../examples/tickets.rt) puts the nearest deadlines
first and leaves unscheduled tickets at the end. Within each deadline,
review tickets without a priority first, then work from high to low
priority.

```sql
ORDER BY days_left ASC NULLS LAST, priority DESC NULLS FIRST
```

Call [`sort_by_many_with_nulls`](../API.md#sorting-a-batch) with
`(SortKey::Asc("days_left"), Nulls::Last)` and
`(SortKey::Desc("priority"), Nulls::First)`. The queue starts with
ticket 45 for review, followed by 46 at priority 5. Tickets 43 and 47
tie at priority 3 and stay in arrival order.

## Group a file by two columns

Report the number of rows, number of measurements and mean reading for
each station and channel. Station spelling varies, so the query trims
and lowercases it before grouping.

```rust
use dataframe::{Agg, Scan, col};
use dataframe::csv::CsvType;

let schema = [("site", CsvType::Utf8), ("channel", CsvType::Int32), ("value", CsvType::Int64)];
let mut input = &b"site,channel,value\nPier,1,4\nHill,2,\n PIER,1,7\nPier,1,10\nPier,2,3\n"[..];
let report = Scan::new()
    .with_expr("site", col("site").trim().lowercase().categorize())
    .group_by(&["site", "channel"], &[
        Agg::size("rows"),
        Agg::count("value", "valid"),
        Agg::mean("value", "mean"),
    ]).unwrap()
    .collect_csv(&mut input, &schema, 2).unwrap();

assert_eq!(report.int64("rows").unwrap(), &[Some(3), Some(1), Some(1)]);
assert_eq!(report.int64("valid").unwrap(), &[Some(3), Some(0), Some(1)]);
assert_eq!(report.float64("mean").unwrap(), &[Some(7.0), None, Some(3.0)]);
```

| site | channel | rows | valid | mean |
| --- | ---: | ---: | ---: | ---: |
| pier | 1 | 3 | 3 | 7 |
| hill | 2 | 1 | 0 | null |
| pier | 2 | 1 | 1 | 3 |

The first two input batches contain one and two readings for Pier on
channel 1. The mean is `(4 + 7 + 10) / 3`. Averaging the batch means
would give `6.25`. Hill still appears because its row has a key, even
though its only measurement is missing.

## Add batches directly

Use `GroupReport` when another part of your program supplies batches.
Groups appear in the order their full keys first occur. Nulls at the
same key positions compare equal.

```rust
use dataframe::{Agg, Column, GroupReport, RecordBatch};

let data = RecordBatch::new(vec![
    ("sensor".into(), Column::Int32(vec![None, Some(9), None])),
    ("value".into(), Column::Int32(vec![Some(2), None, Some(5)])),
]).unwrap();
let mut groups = GroupReport::new(&["sensor"], &[
    Agg::sum("value", "total"),
    Agg::min("value", "low"),
    Agg::max("value", "high"),
]).unwrap();
groups.update(&data.slice(0, 2)).unwrap();
groups.update(&data.slice(2, 1)).unwrap();
let out = groups.finish().unwrap();
assert_eq!(out.int32("sensor").unwrap(), &[None, Some(9)]);
assert_eq!(out.int64("total").unwrap(), &[Some(7), None]);
```

The report keeps distinct keys and aggregate state. Memory grows with
group cardinality. Grouping by a unique identifier can require as many
groups as rows. For [categorical keys](text.md), the same label joins
the same group even when its local code changes.

An update error invalidates the report. For a checked integer sum, the
error identifies the output name and the zero-based input row across
updates. A scan counts the rows reaching the report after its filters
and limits.
