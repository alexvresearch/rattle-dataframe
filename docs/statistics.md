# Grouping and time series

[DataFrames for Rattle](README.md) · [API reference](../API.md#groups)

Two detectors report pulse counts at irregular intervals. Compare the detectors,
then check how a spike affects the average for detector A over the last two
samples and over each ten-second interval.

## Compare the detectors

Each row contains a detector ID, the elapsed seconds, and the pulse count.
Group once and reuse the groups to count samples and total the pulses.

```rust
let readings = DataFrame::new(vec![
    ("B", 1i64, 8i64), ("A", 3, 10), ("A", 9, 12),
    ("B", 9, 9), ("A", 10, 14), ("A", 31, 28),
]);
let detectors = readings.group_by(|r| r.0);
assert_eq!(detectors.count().rows(), &[("A", 4), ("B", 2)]);

let totals = detectors.describe(|r| r.2);
assert_eq!(totals.rows()[0].1.sum, 64i128);
assert_eq!(totals.rows()[1].1.sum, 17i128);
let first = detectors.agg(|rows| rows[0].2);
assert_eq!(first.rows(), &[("A", 10), ("B", 8)]);
```

Detector B reports first, but the results list A first because groups follow
key order. Within each group, `agg` sees the rows in input order.

## Choose the integer range

If your output must fit in an `i64`, use `group_sum`. Check the boundary with
a synthetic reading of `i64::MAX`. The next pulse triggers an error
even if a later correction would bring the total back in range.

```rust
let readings = DataFrame::new(vec![("A", i64::MAX), ("A", 1), ("A", -1)]);
let checked = readings.group_sum(|r| r.0, |r| r.1);
assert_eq!(checked.unwrap_err(), dataframe::SumOverflow("A"));

let wide = readings.describe(|r| r.1).unwrap();
assert_eq!(wide.sum, i64::MAX as i128);
let counts = DataFrame::new(vec![u64::MAX, 1]);
assert_eq!(counts.describe_u64(|n| *n).unwrap().sum, 1u128 << 64);
```

`describe` adds signed counts in `i128`. For unsigned counts, `describe_u64`
uses `u128`. Both keep the sum exact and return a floating-point mean.

## Measure the effect of a spike

Compare the mean with the median for detector A. Request all three quartiles
together so `quantiles_f64` sorts the values once.

```rust
let counts = DataFrame::new(vec![10.0f64, 12.0, 14.0, 28.0]);
let stats = counts.describe_f64(|n| *n).unwrap().unwrap();
assert_eq!(stats.mean, 16.0);
let quartiles = counts.quantiles_f64(&[0.25, 0.5, 0.75], |n| *n).unwrap().unwrap();
assert_eq!(quartiles, vec![11.5, 13.0, 17.5]);
```

The spike pulls the mean above the median of 13. The upper quartile lies
a quarter of the way from 14 to 28. The results follow the requested order.
Use `median_f64` when you only need the middle value.

Both calls return `Ok(None)` for an empty table and reject NaN and infinity.
`describe_f64` also checks for overflow as it adds each reading.

## Follow the last two samples

Sort by time before you calculate a running total or a trailing average.
Both operations include the current row and preserve one result per reading.

```rust
let readings = DataFrame::new(vec![(10i64, 14i64), (3, 10), (31, 28), (9, 12)]);
let ordered = readings.sort_by_key(|r| r.0);
let total = ordered.cumulative_sum(|r| r.1);
assert_eq!(total.rows(), &[10i128, 22, 36, 64]);
let means = ordered.rolling_mean(2, |r| r.1).unwrap();
assert_eq!(means.rows(), &[None, Some(11.0), Some(13.0), Some(21.0)]);
```

The first window lacks a second sample, so its mean is `None`. The last
window includes readings 21 seconds apart. Use `rolling_sum` for the total
over those same rows. A width of zero returns `Err(ZeroWindow)`.

## Compare observations within each detector

Interleaved records need a separate previous value per detector. The
first observation of each detector has no predecessor. The next one
can be compared with it even when another detector reported in between.

```rust
let samples = DataFrame::new(vec![("A", 10i64), ("B", 12), ("A", 14), ("B", 9)]);
let changes = samples.diff_i64_by(1, |r| r.0, |r| r.1);
assert_eq!(changes.rows(), &[None, None, Some(4), Some(-3)]);

let peaks = samples.transform_by(|r| r.0, |group| {
    group.iter().map(|r| r.1).max().unwrap()
});
assert_eq!(peaks.rows(), &[14, 12, 14, 12]);
```

Use `group_by` to return one result per detector. Use `transform_by` to
keep one result per observation and align it with the original rows.

## Measure variation within groups

A detector with a single reading has a population variance of zero,
but a sample variance needs at least two readings.

```rust
let readings = DataFrame::new(vec![("A", 10.0f64), ("B", 4.0), ("A", 14.0)]);
let groups = readings.group_by(|r| r.0);
let population = groups.variance_f64(0, |r| r.1).unwrap();
let sample = groups.variance_f64(1, |r| r.1).unwrap();
assert_eq!(population.rows(), &[("A", Some(4.0)), ("B", Some(0.0))]);
assert_eq!(sample.rows(), &[("A", Some(8.0)), ("B", None)]);
```

[Standard deviation, covariance and correlation](../API.md#variance-and-correlation)
also retain groups whose results are undefined.

## Compare ten-second intervals

Use `resample` to group readings by elapsed time. Give the width and timestamps
in the same unit. Each interval starts at a multiple of the width.

```rust
let readings = DataFrame::new(vec![(10i64, 14i64), (3, 10), (31, 28), (9, 12)]);
let buckets = readings.resample(10, |r| r.0, |r| r.1 as f64).unwrap();
let means = buckets.select(|b| (b.start, b.mean));
assert_eq!(means.rows(), &[(0i64, 11.0), (10, 14.0), (30, 28.0)]);
let first = &buckets.rows()[0];
assert_eq!((first.open, first.close), (10.0, 12.0));
```

The reading at second 10 starts a new interval. No samples fall in
`[20, 30)`, so there is no row for second 20. The last interval contains
only the spike, which gives a mean of 28 instead of the two-sample mean of 21.

`resample` puts readings in time order and keeps ties in input order.
For separate intervals per detector, call `resample` on the groups.

[Continue to Joining and reshaping tables](joins.md)
