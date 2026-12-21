# Joining and reshaping tables

[DataFrames for Rattle](README.md) · [API reference](../API.md#joins)

For nullable `RecordBatch` columns, see [named joins](named-joins.md).
The examples here use typed rows.

Each weather reading records a station code, an hour and a temperature in
degrees Celsius. Choose a join by deciding how many rows you want for each
reading.

## Look up one station name per reading

Use `left_join` when each code should have one entry in the station directory.
Readings can repeat a code. A missing station leaves the name as `None` and
keeps the reading in its original position.

```rust
let readings = DataFrame::new(vec![("N", 8, 21), ("S", 9, 0), ("N", 9, 22)]);
let stations = DataFrame::new(vec![("N", "North Pier")]);

let joined = readings.left_join(&stations, |r| r.0, |s| s.0).unwrap();
let report = joined.select(|(r, s)| (r.1, r.2, s.map(|station| station.1)));
assert_eq!(report.rows(), &[
    (8, 21, Some("North Pier")), (9, 0, None), (9, 22, Some("North Pier")),
]);
```

## Make one row per contact

A station can have several contacts. `left_join` rejects the repeated code.
Use an inner join to pair each reading with every contact at its station.

```rust
use dataframe::{DuplicateKey, JoinKind};

let readings = DataFrame::new(vec![("N", 8, 21), ("S", 9, 0), ("N", 9, 22)]);
let contacts = DataFrame::new(vec![("N", "Ada"), ("N", "Ben")]);
let lookup = readings.left_join(&contacts, |r| r.0, |c| c.0);
assert_eq!(lookup.unwrap_err(), DuplicateKey("N"));

let pairs = readings.join(&contacts, |r| r.0, |c| c.0, JoinKind::Inner);
let notices = pairs.select(|(r, c)| (r.unwrap().1, c.unwrap().1));
assert_eq!(notices.rows(), &[(8, "Ada"), (8, "Ben"), (9, "Ada"), (9, "Ben")]);
```

Two readings at N and two contacts produce four notices. S has no contact,
so the inner join skips it. Use `JoinKind::Left` to keep that reading too.
Handle the missing contact as `None` in that case.

## Find stations without contacts

If you only need to check coverage, use `partition_by_key`. Each reading
appears once across the two tables, even when several contacts match.

```rust
let readings = DataFrame::new(vec![("N", 8, 21), ("S", 9, 0), ("N", 9, 22)]);
let contacts = DataFrame::new(vec![("N", "Ada"), ("N", "Ben")]);

let split = readings.partition_by_key(&contacts, |r| r.0, |c| c.0);
assert_eq!(split.matched.rows(), &[&("N", 8, 21), &("N", 9, 22)]);
assert_eq!(split.unmatched.rows(), &[&("S", 9, 0)]);
```

## Find the last calibration at reading time

For a single station, match each reading to the latest calibration at or
before its hour. A backward as-of join keeps future calibrations out of the
report. Sort both tables by time first. Run the join separately for each
station because it compares timestamps alone.

```rust
use dataframe::AsOfStrategy;

let hours = DataFrame::new(vec![8i64, 9, 10, 13]);
let offsets = DataFrame::new(vec![(7i64, -1), (10, 2)]);
let joined = hours.asof_join(
    &offsets, |hour| *hour, |change| change.0, AsOfStrategy::Backward, Some(2),
).unwrap();
let corrections = joined.select(|pair| pair.1.map(|change| change.1));
assert_eq!(corrections.rows(), &[Some(-1), Some(-1), Some(2), None]);
```

The two-hour limit includes hour 9, exactly two hours after the first
calibration. At hour 13 the latest calibration is three hours old.

## Compare stations by hour

Pivot on station and hour to put each hour in its own column. The third
closure supplies each cell's temperature. If several readings share a
station and hour, choose one or aggregate them first. Otherwise `pivot`
returns `DuplicateCell`.

```rust
let readings = DataFrame::new(vec![("S", 9, 0), ("N", 8, 21), ("N", 9, 22)]);
let wide = readings.pivot(|r| r.0, |r| r.1, |r| r.2).unwrap();
assert_eq!(wide.columns(), &[8, 9]);
assert_eq!(wide.rows(), &[
    ("N", vec![Some(21), Some(22)]),
    ("S", vec![None, Some(0)]),
]);

let long = wide.unpivot();
assert_eq!(long.rows(), &[("N", 8, 21), ("N", 9, 22), ("S", 9, 0)]);
```

Station S has no reading at hour 8 and recorded zero at hour 9. `unpivot`
skips the missing cell and keeps the zero. It consumes the wide table and
returns the readings in station and hour order.

[Continue to Arrow and Parquet](columnar.md)
