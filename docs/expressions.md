# Named column expressions

[User guide](README.md) · [Expression reference](../API.md#named-column-expressions) · [Calendar grouping](dates.md)

Use `col` to build a calculation against a [record batch](columnar.md). Names
are resolved when the expression runs, so the same expression can be used
on batches with different column orders. Use the same expressions to
[clean text](text.md), [query files](scans.md) or compute columns before
[grouping a stream](reports.md).

## Average the rates above a threshold

Each reading records a volume and a duration. Compute litres per hour, keep
readings of at least 10 litres per hour and take the mean at each station.

```rust
use dataframe::{col, Column, NumericType, RecordBatch};
use dataframe::expr::lit_f64;

let readings = RecordBatch::new(vec![
    ("station".to_string(), Column::Int32(vec![Some(7), Some(2), Some(7), Some(2), Some(7)])),
    ("litres".to_string(), Column::Int64(vec![Some(25), Some(9), Some(45), Some(24), None])),
    ("hours".to_string(), Column::Int32(vec![Some(2), Some(3), Some(3), Some(2), Some(1)])),
]).unwrap();

let rate = col("litres").cast(NumericType::Float64)
    .div(col("hours").cast(NumericType::Float64));
let result = readings.with_expr("rate".to_string(), &rate).unwrap()
    .filter_expr(&col("rate").ge(lit_f64(10.0))).unwrap()
    .group_mean("station", "rate").unwrap();

assert_eq!(result.int32("station").unwrap(), &[Some(7), Some(2)]);
assert_eq!(result.float64("rate").unwrap(), &[Some(13.75), Some(12.0)]);
```

Station 7 contributes 12.5 and 15 litres per hour. Its missing volume produces
a null rate and a null comparison, so the filter skips it. The result is an
unweighted mean of the remaining rates. To weight readings by duration, divide
total volume by total hours instead.

`with_expr` consumes the batch and adds or replaces one column. It evaluates
the expression before replacing anything. `filter_expr` copies matching rows
in order. `group_mean` returns the key and result in first-seen key order.
All three operations work directly on columns.

## Combine conditions

On `main`, use `and`, `or` and `not` with Boolean expressions. This scan keeps
urgent shipments even when the delay is unknown. It also keeps shipments
delayed by at least 15 minutes when cancellation is explicitly false.

```rust
use dataframe::{col, Column, Input, RecordBatch, Scan, Schema};
use dataframe::expr::lit_i32;

let shipments = RecordBatch::new(vec![
    ("id".into(), Column::Int32(vec![Some(1), Some(2), Some(3), Some(4)])),
    ("delay".into(), Column::Int32(vec![None, Some(20), Some(30), Some(40)])),
    ("cancelled".into(), Column::Boolean(vec![None, Some(false), Some(true), None])),
    ("urgent".into(), Column::Boolean(vec![Some(true), None, Some(false), Some(false)])),
]).unwrap();
let late = col("delay").ge(lit_i32(15)).and(col("cancelled").not());
let report = Scan::new().filter(col("urgent").or(late)).select(&["id"]);
let schema = Schema::union(&[&shipments]).unwrap();
let out = report.collect_files(&schema, [Input::batch(shipments)]).unwrap();
assert_eq!(out[0].int32("id").unwrap(), &[Some(1), Some(2)]);
```

False determines an `and` result and true determines an `or` result, even
when the other operand is null. Otherwise a null operand gives null.
Shipment 4 has unknown cancellation status, so its predicate is null and
the filter drops it. Negating a null leaves it null.

Both operands run in order. To guard a division, filter out zero divisors
in an earlier scan step. [Parquet scans](scans.md#inspect-a-parquet-query)
can prune groups for a pair of direct comparisons on one integer column.
On `CompactBatch`, `and` and `or` temporarily expand the referenced columns and the first column that
supplies the row count.

## Handle zero durations

Integer division truncates toward zero. Cast both sides before division when
fractions matter. A present zero denominator fails the calculation as soon
as a row has both operands. If zero means an invalid reading, remove it first.

```rust
use dataframe::{col, Column, ExprError, RecordBatch};
use dataframe::expr::lit_i32;

let b = RecordBatch::new(vec![
    ("metres".to_string(), Column::Int32(vec![Some(24), Some(15), None])),
    ("seconds".to_string(), Column::Int32(vec![Some(3), Some(0), Some(5)])),
]).unwrap();
let speed = col("metres").div(col("seconds"));
assert_eq!(b.eval(&speed).unwrap_err(), ExprError::DivisionByZero(1));

let valid = b.filter_expr(&col("seconds").gt(lit_i32(0))).unwrap();
assert_eq!(valid.eval(&speed).unwrap(), Column::Int32(vec![Some(8), None]));
```

`eval` returns a column without changing the input. A Boolean result can
also be passed to `filter` as a mask. Use [batch editing](columnar.md#clean-and-combine-batches)
to fill a missing value before evaluating a calculation.
