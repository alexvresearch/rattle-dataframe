# Select columns and choose values

[User guide](README.md) · [Selector reference](../API.md#column-selectors) · [File queries](scans.md)

## Choose a family of measurements

Combine a name test with a type test to keep numeric readings and
drop text labels that share the same prefix. A union returns each
matching column once, in the order it appears in the batch.

```rust
use dataframe::{Column, RecordBatch, Selector};

let batch = RecordBatch::new(vec![
    ("id".into(), Column::Int32(vec![Some(7)])),
    ("air_c".into(), Column::Float64(vec![Some(21.0)])),
    ("air_label".into(), Column::Utf8(vec![Some("indoor".into())])),
    ("air_rh".into(), Column::Int32(vec![Some(60)])),
]).unwrap();
let readings = Selector::starts_with("air_").and(Selector::numeric());
let pick = readings.or(Selector::named("id"));
assert_eq!(pick.names(&batch).unwrap(), vec!["id", "air_c", "air_rh"]);
let selected = batch.select_by(&pick).unwrap();
assert_eq!(selected.columns().len(), 3);
```

Use `names` to inspect the result without copying values. For a fixed
order, call `batch.project(&["air_rh", "id"])`. Selectors resolve against
the columns visible at their position in the query. A derived column
can change which types match.

## Fill gaps from a backup column

The primary sensor wins whenever its value is present. Use the backup
only for gaps. Apply a separate Boolean mask to choose between the
reading and a sentinel value.

```rust
use dataframe::{Column, RecordBatch, col};
use dataframe::expr::lit_i64;

let input = RecordBatch::new(vec![
    ("sensor".into(), Column::Int64(vec![Some(0), None, None, Some(7)])),
    ("backup".into(), Column::Int64(vec![Some(9), Some(4), None, None])),
    ("online".into(), Column::Boolean(vec![Some(true), Some(true), Some(true), None])),
]).unwrap();
let reading = col("sensor").fill_null(col("backup"));
let result = col("online").if_else(reading, lit_i64(-1));
assert_eq!(input.eval(&result).unwrap(),
    Column::Int64(vec![Some(0), Some(4), None, Some(-1)]));
```

A null predicate chooses the second branch. A selected null remains
null. Both branches run eagerly and must have the same type. A division
in the unselected branch can still fail. Filter invalid divisors before
the calculation when those rows should be discarded.

In a Parquet scan the reader retains every referenced source column,
including a fallback or a predicate omitted by the final projection.
Inspect the list with [`explain_parquet`](scans.md).
