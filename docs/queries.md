# Querying rows

[DataFrames for Rattle](README.md) · [API reference](../API.md#transformations)

Build a leaderboard from lap times. A runner can record several laps.
Only their fastest lap counts, and a time of 60 seconds or less qualifies.

## Inspect the laps

Each row pairs a runner's name with a lap time in seconds. The first tuple
sets the row type to `(&str, i64)`. Use `select` to pull out the times.

```rust
let laps = DataFrame::new(vec![
    ("Mia", 64i64), ("Sol", 60), ("Mia", 60), ("Kai", 58),
]);
assert_eq!(laps.head(2), &[("Mia", 64), ("Sol", 60)]);

let seconds = laps.select(|lap| lap.1);
assert_eq!(seconds.rows(), &[64i64, 60, 60, 58]);
assert_eq!(laps.len(), 4);
```

`head` borrows a slice. `select` builds a new table. Both leave `laps`
available for another query.

## Catch invalid times

Use `try_select` when every time must parse. Here the error carries the
first invalid token, so you can locate the problem in the input.

```rust
let raw = DataFrame::new(vec!["64", "DNS", "60", "?", "58"]);
let parsed = raw.try_select(|s| s.parse::<i64>().map_err(|_| *s));
assert_eq!(parsed.unwrap_err(), "DNS");

let valid = raw.filter_map(|s| s.parse::<i64>().ok());
assert_eq!(valid.rows(), &[64i64, 60, 58]);
```

The first query stops at `"DNS"` and returns no partial table. Use the
second query only if you intend to skip every invalid token, including `"?"`.

## Keep missing times separate

Store a missing time as `None`. Skip it in the timing report or display
`"DNS"` for a runner who did not start.

```rust
let times = DataFrame::new(vec![Some("64"), None, Some("60")]);
assert_eq!(times.drop_missing().rows(), &["64", "60"]);
assert_eq!(times.fill_missing("DNS").rows(), &["64", "DNS", "60"]);
assert_eq!(times.len(), 3);
```

## Rank each runner once

Sort by time before removing duplicates. `unique_by` keeps the first lap
for each name. Deduplicating first would keep Mia's slower lap.

```rust
let laps = DataFrame::new(vec![
    ("Mia", 64i64), ("Sol", 60), ("Mia", 60), ("Kai", 58),
]);
let best = laps.sort_by_key(|lap| lap.1).unique_by(|lap| lap.0);
assert_eq!(best.rows(), &[("Kai", 58), ("Sol", 60), ("Mia", 60)]);
```

The sort is stable. Sol recorded 60 before Mia, so Sol stays ahead in
the tie. Both methods consume their input. Use `best.into_rows()` to
take the final vector without cloning it.

## Select the fastest laps

When you only need a few results, `bottom_k_by` keeps the best candidates
as it scans the table. It borrows the winning rows. A tie for the final
position goes to the earlier lap.

```rust
let laps = DataFrame::new(vec![("Mia", 64), ("Sol", 60), ("Mia", 60), ("Kai", 58)]);
let fastest = laps.bottom_k_by(2, |lap| lap.1);
assert_eq!(fastest.select(|lap| lap.0).rows(), &["Kai", "Sol"]);
assert_eq!(laps.rank_by(|lap| lap.1).rows(), &[4, 2, 2, 1]);
assert_eq!(laps.dense_rank_by(|lap| lap.1).rows(), &[3, 2, 2, 1]);
assert_eq!(laps.value_counts(|lap| lap.0).rows(), &[("Mia", 2), ("Sol", 1), ("Kai", 1)]);
```

Use `top_k_by` for a score where a larger value wins. Both methods
return individual rows. To award one place per runner, keep each
runner's best lap before selecting the winners.

## Find the first qualifiers

Use `filter_select` to get every qualifying name in input order. It
projects only matching rows and avoids cloning the laps into a separate
filtered table.

```rust
let laps = DataFrame::new(vec![
    ("Mia", 64i64), ("Sol", 60), ("Mia", 60), ("Kai", 58),
]);
let all = laps.filter_select(|lap| lap.1 <= 60, |lap| lap.0);
assert_eq!(all.rows(), &["Sol", "Mia", "Kai"]);

let first_two = laps.lazy()
    .filter(|lap| lap.1 <= 60)
    .limit(2)
    .select(|lap| lap.0)
    .collect();
assert_eq!(first_two.rows(), &["Sol", "Mia"]);

let early = laps.lazy().limit(2).filter(|lap| lap.1 <= 60).count();
assert_eq!(early, 1);
```

The lazy query borrows `laps` and starts reading when you call `collect`.
It stops after the second match, before Kai's lap. Move `limit(2)` before
`filter` to inspect only the first two attempts. Then only Sol qualifies.

[Continue to Grouping and time series](statistics.md)
