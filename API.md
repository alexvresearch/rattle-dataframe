# DataFrame API

[User guide](docs/README.md) · [Getting started](docs/getting-started.md) · [Examples](examples/)

Import `dataframe::DataFrame` in a Rattle program. Each table owns a vector of rows of one type `T`. Methods run immediately unless you start a [lazy pipeline](#lazy-execution). A selector is a function that reads a row, such as `|row| row.city` for a struct or `|(city, _)| *city` for a tuple.

[Rows](#rows) · [Intervals](#intervals) · [Transformations](#transformations) · [Ranking](#ranking-and-frequency) · [Lazy execution](#lazy-execution) · [Groups](#groups) · [Windows](#windows) · [Time series](#fixed-width-time-series) · [Reshaping](#reshaping) · [Joins](#joins) · [Named joins](#named-joins) · [Multi-file scans](#multi-file-scans) · [Time windows](#time-based-windows) · [Typed columns](#typed-columns) · [Expressions](#named-column-expressions) · [Dates](#dates-and-timestamps) · [Bounded reads](#bounded-reads) · [Arrow IPC](#arrow-ipc) · [Parquet](#parquet) · [CSV](#csv) · [Proofs](#proofs)

## Rows

| Call | Result |
| --- | --- |
| `DataFrame::new(rows)` | Move a `Vec<T>` into a table. |
| `df.rows()` | Borrow all rows as `&[T]`. |
| `df.len()`, `df.is_empty()` | Get the number of rows or check for an empty table. |
| `df.head(n)`, `df.tail(n)` | Borrow up to `n` rows from either end. |
| `df.slice(start, len)` | Borrow at most `len` rows starting at a zero-based offset. An offset past the end returns an empty slice. |
| `df.into_rows()` | Consume the table and take back the vector without cloning. |

## Select Series rows

For a series with integer labels `[1, -1, 0]` and values `[4, 8, 9]`,
`s.loc(&Scalar::Int64(Some(-1)))` finds the label `-1` and returns
`Ok(Located::Scalar(Scalar::Int64(Some(8))))`.
`s.iloc(&Scalar::Int64(Some(-1)))` reads the final row and returns
`Ok(Scalar::Int64(Some(9)))`.

| Call | Result |
| --- | --- |
| `s.positions(&key)` | Every matching zero-based row in source order, or an empty vector. |
| `s.loc(&key)` | One match gives `Located::Scalar`, including a typed null. Multiple matches give `Located::Series`. A miss returns `SelectionError::MissingLabel`. |
| `s.loc_many(&keys)` | A series in request order. Each key contributes all of its rows, even on repeated requests. Any missing label fails the whole call with `MissingLabel`. |
| `s.iloc(&key)` | A scalar at a signed position. Accepts non-null `Int32` and `Int64`. Other keys give `InvalidPosition`. Positions below `-len` or at least `len` give `OutOfBounds`. |

Labels require matching scalar types. Categories use their UTF-8 labels.
A typed null key matches null labels of the same type. Floating labels use
ordinary floating-point equality, so NaN never matches. Timestamps must
agree on unit and zone. Each requested label scans the index once.

For labels `[b, a, b]`, asking for `[b, a, b]` selects rows
`[0, 2, 1, 0, 2]`. Series results keep the name, label and value types,
and category dictionaries, even for an empty request. Both columns use
the same row positions. The constructor checks their lengths again and
reports `SelectionError::LengthMismatch` if they disagree.

## Intervals

`Interval::new(left, right, closed)` takes ordered `i64` bounds and an `IntervalClosed` value
(`Left`, `Right`, `Both` or `Neither`). For example, `(2, 5]` uses `Right` and contains 5.
`length()` and `midpoint_twice()` return exact `i128` values, here 3 and 7.
Equal bounds give an empty interval unless both ends are closed.
`overlaps` returns false if either interval is empty. A shared boundary counts
when both intervals include it. For example, `[2, 2]` overlaps `[2, 5)` but
does not overlap `(2, 5]`.

`IntervalArray::from_tuples` accepts optional endpoint pairs, `from_breaks` uses consecutive
optional boundaries and `from_arrays` pairs two equally long slices of optional bounds.
Pass the closure last. `intervals()` borrows the results in input order, including missing
rows. Both ends must be missing together. After the length check, validation reports the first
one-sided pair before any reversed pair. `IntervalError` uses zero-based positions.

### Look up interval labels

Move a validated array into `IntervalIndex::new`. Use `labels()` to borrow the array.
Each call to `positions` scans the labels once and returns a `Vec<usize>` of zero-based
positions in input order. Repeated labels keep their original positions. A miss
gives an empty vector.

```rust
use dataframe::{Interval, IntervalArray, IntervalClosed, IntervalIndex, IntervalQuery};

let labels = IntervalArray::from_tuples(
    &[Some((2, 5)), None, Some((-3, 2)), Some((2, 5))],
    IntervalClosed::Right,
).unwrap();
let index = IntervalIndex::new(labels);
assert_eq!(index.positions(IntervalQuery::Point(2)), vec![2]);
assert_eq!(index.positions(IntervalQuery::Exact(None)), vec![1]);
let query = Interval::new(2, 5, IntervalClosed::Right).unwrap();
assert_eq!(index.positions(IntervalQuery::Exact(Some(query))), vec![0, 3]);
let touching = Interval::new(5, 7, IntervalClosed::Left).unwrap();
assert_eq!(index.positions(IntervalQuery::Overlap(touching)), vec![0, 3]);
```

`Exact` compares both ends and the closure, even for an empty interval.
Only `Exact(None)` matches a missing label. Empty intervals contain no point
and never overlap another interval.

### Cut values into bins

`cut(values, edges, closed, include_lowest, duplicates)` accepts nullable
`i64` values and explicit `i64` edges. It returns one `Option<usize>` per
value in input order. A code is the zero-based bin number after handling
duplicate edges. Missing values and points outside every bin receive `None`.

```rust
use dataframe::{cut, CutClosed, DuplicateEdges};

let xs = [Some(0), Some(1), Some(2), Some(3)];
let bins = cut(&xs, &[0, 1, 2], CutClosed::Right, false, DuplicateEdges::Reject).unwrap();
assert_eq!(bins, vec![None, Some(0), Some(1), None]);
```

Here the bins are (0, 1] and (1, 2]. Setting `include_lowest` to true also
assigns 0 to the first bin. `CutClosed::Left` gives [0, 1) and [1, 2)
regardless of that flag. All comparisons use signed integers directly.

Edges are checked from left to right even when the values slice is empty.
`CutError::Descending(i)` reports a decrease. For three or more edges,
`DuplicateEdges::Reject` reports `CutError::Duplicate(i)` on a repeat and
`DuplicateEdges::Drop` collapses each equal run. Both errors refer to the
first offending edge in the original slice, starting at zero.

- An empty edge slice gives `CutError::TooFewEdges`.
- A single edge defines no bins, so every code is missing. This also applies
  when dropping duplicates from three or more equal edges leaves one edge.
- Exactly two equal edges define one zero-width bin under either duplicate
  policy. For either closure, the bin contains just the edge value when
  `include_lowest` is true and is empty otherwise.

The implementation checks the edges once and scans up to all bins per value.
It does not infer equal-width or quantile bins, generate categorical labels
or support floating-point, datetime or duration bounds. The
[contracts](dataframe_frame/specs/Intervals.antt) specify ordered positions,
edge errors and codes. See the [caller examples](tests/interval_index.rt).

## Weighted sampling with replacement

Give each row a nonnegative `u64` weight. A ticket is an integer from zero
up to the sum of the weights, excluding that sum. The first row gets the
first block of tickets, the second gets the next block, and so on.
A zero weight skips that row. For a random sample, supply independent
uniform tickets from your own random number generator. Use a uniform
range sampler. Taking a random integer modulo the total can favor some
tickets when the total does not evenly divide the generator’s range.

```rust
use dataframe::DataFrame;

let df = DataFrame::new(vec![10, 20, 30]);
let table = df.weighted_rows(&[0, 2, 1]).unwrap();
assert_eq!(table.total(), 3);
let sample = table.sample(&[1, 2, 0]).unwrap();
assert_eq!(sample.rows(), &[&20, &30, &20]);
```

Build the table once in O(n) time and space. Each ticket takes O(log n)
time. Rows are borrowed in ticket order and can repeat. For a single
sample, use `df.weighted_sample(&weights, &tickets)`.

The [sampler](dataframe_frame/src/weighted.rt) returns `WeightError` for
mismatched lengths, a total above `u64::MAX`, zero total weight or an
out-of-range ticket. An invalid ticket reports its draw position and
discards the partial result. The [contracts](dataframe_frame/src/weighted.rt)
guarantee success when the lengths match, the weight sum is in
`1..=u64::MAX` and every ticket is below that sum. Each draw selects a
row with positive weight whose interval contains the ticket.

The [error contracts](dataframe_frame/specs/Weighted.antt) identify the
first row that makes the sum overflow or the first invalid ticket after
the weights pass validation. The [tests](tests/weighted_sample.rt) cover
both positions and check the order of repeated draws.

## Transformations

| Call | Behavior |
| --- | --- |
| `df.select(project)` | Compute one new row per input row. The output type can differ from `T`. |
| `df.filter(keep)` | Clone rows that satisfy the predicate, in input order. Requires `T: Clone`. |
| `df.filter_select(keep, project)` | Project just the matching rows in input order, without cloning or building a filtered table. |
| `df.filter_map(project)` | Keep the value inside each `Some` and skip each `None`. |
| `df.try_select(project)` | Collect successful conversions into a table. Stop at the first `Err` and return that error. |
| `df.sort_by_key(key)` | Consume the table and sort it stably in ascending key order. |
| `df.unique_by(key)` | Consume the table and keep only the first row for each key, in input order. |
| `df.concat(other)` | Consume two tables of the same row type. Append the second table after the first. |

The [optional parcel example](examples/parallel/README.md)
compares `try_select` with independent projections on a Parallel pool.
It checks a row budget before dispatch and reports the earliest invalid
row. The library keeps serial execution by default.

Use `filter_select` when you need all the matches. It tests each row once and calls the projection only for matches. Both callbacks accept borrowed rows and can update their own state. Predicates can run ahead of projections within a batch. For row-by-row evaluation or an early limit, use a [lazy query](#lazy-execution).

```rust
let samples = DataFrame::new(vec![("a", 4), ("b", 0), ("c", 6)]);
let rates = samples.filter_select(|r| r.1 != 0, |r| (r.0, 12 / r.1));
assert_eq!(rates.rows(), &[("a", 3), ("c", 2)]);
```

For a `DataFrame<Option<T>>`, `drop_missing()` removes missing entries and `fill_missing(value)` replaces them. Both return `DataFrame<T>` and require `T: Clone`. To work with one optional field, project it first.

```rust
let df = DataFrame::new(vec![("a", Some(2)), ("b", None), ("c", Some(0))]);
let values = df.select(|row| row.1);
assert_eq!(values.drop_missing().rows(), &[2, 0]);
assert_eq!(values.fill_missing(-1).rows(), &[2, -1, 0]);
```

### Limited fills by group

Use `GroupFill::forward(limit)` to carry a reading through at most
`limit` consecutive missing samples of the same key. Use
`GroupFill::backward(limit)` to use the next observation instead.
Each present value stays unchanged and starts a fresh allowance.
A zero limit preserves every gap. Only `None` is missing, so a
floating-point NaN counts as an observation.

`fill.push(rows)` takes a borrowed slice of `(K, Option<V>)` pairs
such as `frame.rows()` and returns a `Vec<Option<V>>` in the same
order. Keys must implement `Ord`. Both keys and values must clone
without changing their value. A `None` key forms its own group.

Order rows as you want them processed. The fill uses position within
each group, so interleaved groups do not consume each other's limits.
For forward fill, send batches from first to last. For backward fill,
send batches from last to first, keeping the original order inside
each batch. Empty batches have no effect. Call `fill.reset()` before
starting an unrelated stream.

The [sensor example](examples/sensor_fill.rt) carries a reading across
a batch boundary. The state retains one key, value and remaining count
per group with an unused allowance. It drops the entry after the last
allowed copy.

### Linear interpolation by group

For a `DataFrame<(K, i32, Option<i32>)>`, each row supplies an ordered
group key, a coordinate and an optional reading. Calling
`frame.interpolate_i32(max_span)` returns
`Result<DataFrame<Option<f64>>, InterpolationError>` in input order.
Groups may interleave. Within each group the coordinates must increase
strictly, even on missing rows. A repeated or decreasing coordinate
gives `InterpolationError::NonIncreasing { row }` at the first offending
zero-based input position.

Each present reading keeps its exact value. A missing reading needs
an earlier and a later observation in its own group. The distance
between those endpoints must be at most `max_span` coordinate ticks.
Otherwise the result stays missing. Zero disables interpolation and
still checks ordering. For observations split across batches, use
[`GroupInterpolation`](#interpolate-across-batches).

For observations `(a, u)` and `(b, v)` around coordinate `x`, the
estimate is `((b - x) * u + (x - a) * v) / (b - a)`. The span is a
`u16` (up to 65,535 ticks). This keeps both weighted products and
their sum exactly representable in binary64 for every `i32` reading.
Only the final division can round. See the [temperature example](examples/interpolate.rt)
for irregular sample times and a two-minute limit.

### Interpolate across batches

`GroupInterpolation::new(max_span)` accepts the same typed rows
and span as `interpolate_i32`. Keys must implement `Ord` and clone without
changing their value. Push each batch in source order. Each successful
`push` takes ownership of that batch and returns the updated state.

For example, site A reports 20 at tick 0 and 10 at tick 4. The missing
reading at tick 1 is in a separate batch. It becomes 17.5 with a span
limit of four. The missing readings before and after site B's only
observation remain missing.

```rust
use dataframe::{DataFrame, GroupInterpolation};
let first = DataFrame::new(vec![("a", 0, Some(20)), ("b", 1, None)]);
let gap = DataFrame::new(vec![("a", 1, None), ("b", 2, Some(11))]);
let last = DataFrame::new(vec![("a", 4, Some(10)), ("b", 5, None)]);
let state = GroupInterpolation::new(4).push(first).unwrap();
let state = state.push(gap).unwrap();
let mut back = state.push(last).unwrap().backward();
let mut pages = Vec::new();
while let Some(page) = back.resolve_next() { pages.push(page); }
pages.reverse();
assert_eq!(pages[0].rows(), &[Some(20.0), None]);
assert_eq!(pages[1].rows(), &[Some(17.5), Some(11.0)]);
assert_eq!(pages[2].rows(), &[Some(10.0), None]);
```

`backward()` closes the input and returns `InterpolationResults<K>`.
Each `resolve_next()` returns one `Some(DataFrame<Option<f64>>)`, last
batch first, then `None` on exhaustion. Empty inputs retain their own
empty output batches. Rows within each batch stay in order. To restore
source order, reverse the list of batches once as above, or write each
batch to its original position as it arrives.

`InterpolationBatchError::NonIncreasing { row }` identifies the first
repeated or decreasing coordinate within a key. Row numbers start at zero
and span all batches, including missing readings.
`InterpolationBatchError::TooManyRows` precedes coordinate checks if
the cumulative count would exceed `usize::MAX`. A failed push consumes
the state. Restart from the first batch with corrected input.

The forward pass keeps the original batches and one optional preceding
observation per row. Each pass also keeps an ordered index per group.
Total retained space grows with rows, batches and groups. The reverse
pass releases one input batch at a time and needs temporary space for
that batch's following observations and answers. It never concatenates
the batches. See the [split tests](tests/interpolate_batches.rt).

## Ranking and frequency

Each method takes an ordered key computed from a borrowed row. Equal keys
retain their input order in top and bottom selections. The examples below
show how ties affect each ranking method.

| Call | Result |
| --- | --- |
| `df.top_k_by(k, key)`, `df.bottom_k_by(k, key)` | Borrow up to `k` rows, largest or smallest first. The heap retains at most `min(k, len)` keys and positions. A zero limit skips evaluation. |
| `df.value_counts(key)` | Return `(key, usize)` rows by descending frequency. Ties follow first appearance. |
| `df.n_unique(key)` | Count distinct keys. An empty input gives zero. |
| `df.duplicated_by(key)` | Return a Boolean per input row. The first occurrence of a key is false, later ones true. |
| `df.rank_by(key)` | One-based ascending rank, with gaps after ties. |
| `df.dense_rank_by(key)` | One-based ascending rank, counting each distinct key once. |
| `df.average_rank_by(key)` | Mean of the one-based positions occupied by equal keys, as a `DataFrame<f64>`. |
| `df.percentile_rank_by(key)` | Average rank divided by the number of rows, as a `DataFrame<f64>`. |

```rust
let scores = DataFrame::new(vec![("A", 3), ("B", 1), ("C", 1), ("D", 4)]);
let best = scores.top_k_by(3, |r| r.1);
assert_eq!(best.select(|r| r.0).rows(), &["D", "A", "B"]);
assert_eq!(scores.rank_by(|r| r.1).rows(), &[3, 1, 1, 4]);
assert_eq!(scores.dense_rank_by(|r| r.1).rows(), &[2, 1, 1, 3]);
assert_eq!(scores.average_rank_by(|r| r.1).rows(), &[3.0, 1.5, 1.5, 4.0]);
assert_eq!(scores.percentile_rank_by(|r| r.1).rows(), &[0.75, 0.375, 0.375, 1.0]);
assert_eq!(scores.value_counts(|r| r.1).rows(), &[(1, 2), (3, 1), (4, 1)]);
```

All ranks and duplicate flags align with the original input. For an
`Option` key, `None` forms its own group before every `Some` and counts
toward the percentile denominator. An empty table gives empty ranks.
A single row has average rank and percentile rank `1.0`. Ties at the
top can give a maximum percentile below `1.0`. See the
[delivery times example](examples/delivery_ranks.rt).

## Lazy execution

Use `df.lazy()` to borrow a table or `df.into_lazy()` to take ownership of its rows. Both return a single-use `LazyFrame`. Building the pipeline reads no rows. A terminal call pulls rows through the operations in the order you wrote them, without allocating intermediate tables.

```rust
let df = DataFrame::new(vec![(1, -5), (2, 7), (3, 4), (4, 9)]);
let first_two = df.lazy()
    .filter(|r| r.1 > 0)
    .select(|r| (r.0, r.1 * 2))
    .limit(2)
    .collect();
assert_eq!(first_two.rows(), &[(2, 14), (3, 8)]);
assert_eq!(df.into_lazy().limit(2).filter(|r| r.1 > 0).count(), 1);
```

| Call | Behavior |
| --- | --- |
| `filter(keep)` | Test a reference to each item. Keep matching items. |
| `select(project)` | Map each item to a new value. |
| `filter_map(project)` | Emit the value of each `Some` and skip `None`. |
| `limit(n)` | Stop pulling after `n` items reach this step. |
| `collect()` | Consume the pipeline and return a `DataFrame` of the output items. |
| `count()` | Consume the pipeline and return the number of output items. |
| `fold(initial, step)` | Consume the pipeline and combine items in order into one value. |

The initial item is `&T` for a borrowed table and `T` for an owned one. For example, `df.lazy().limit(5).collect()` gives a `DataFrame<&T>` tied to `df`. Neither source requires `T: Clone`. Start a fresh pipeline to run another query.

The input table lives in memory. CSV parsing, grouping, sorting and joins are eager. Call `collect()` before using these table operations. There is no query optimizer.

## Groups

`df.group_by(key)` builds a reusable `GroupBy` that borrows the input. Groups appear in key order. Rows within each group keep their original order. Aggregations clone the keys and return a `DataFrame<(K, U)>` with one result per group.

```rust
let df = DataFrame::new(vec![("b", 3i64), ("a", 9), ("b", 1)]);
let groups = df.group_by(|row| row.0);
assert_eq!(groups.count().rows(), &[("a", 1), ("b", 2)]);
let first = groups.agg(|rows| rows[0].1);
assert_eq!(first.rows(), &[("a", 9), ("b", 3)]);
```

- `groups.count()` returns the number of rows in each group as a `usize`.
- `groups.agg(reduce)` calls your function once per nonempty group with a slice of row references, `&[&T]`.

### Numeric summaries

Each summary contains `count: usize`, `min`, `max`, `sum` and `mean: f64`. The minimum and maximum have the selector's type. Integer sums are exact and the mean converts that total to floating point before division.

| Method on a table or group | Selector | Sum | Summary type |
| --- | --- | --- | --- |
| `describe(value)` | `i64` | `i128` | `Summary` |
| `describe_u64(value)` | `u64` | `u128` | `UnsignedSummary` |
| `describe_f64(value)` | `f64` | `f64` | `FloatSummary` |
| `describe_f64_pairwise(value)` | `f64` | `f64` | `FloatSummary` |

For a table, the integer methods return `Option` with `None` for empty input. For groups they return a table of key and summary pairs.

```rust
let df = DataFrame::new(vec![("a", 1.25f32), ("b", 2.0), ("a", 3.75)]);
let stats = df.group_by(|r| r.0).describe_f64(|r| r.1 as f64).unwrap();
assert_eq!(stats.rows()[0].1.mean, 2.5);

let counts = DataFrame::new(vec![u64::MAX, 1]);
assert_eq!(counts.describe_u64(|n| *n).unwrap().sum, 1u128 << 64);
```

The default floating-point summaries use Neumaier compensated summation. `df.describe_f64(value)` returns `Result<Option<FloatSummary>, FloatError>`. Empty input gives `Ok(None)`. NaN and infinite inputs give `FloatError::NonFinite`. A non-finite running sum before or after compensation gives `FloatError::Overflow`, even if later inputs would cancel it. For grouped summaries the result is `Ok(DataFrame<(K, FloatSummary)>)` or `Err((key, error))` for the first failing key in sorted order.

For a faster reduction on well-scaled data, `describe_f64_pairwise` returns the same result type on a table or group. It distributes rows cyclically over four sums and combines them as `(a + b) + (c + d)`. It visits every row of the current group. Nonfinite input takes precedence over overflow within that group. The different addition order can change rounding and which sums overflow. Use `describe_f64` for cancellation or to detect the first failing prefix.

```rust
let df = DataFrame::new(vec![1.0e16f64, 1.0, -1.0e16, 0.0]);
assert_eq!(df.describe_f64(|x| *x).unwrap().unwrap().sum, 1.0);
assert_eq!(df.describe_f64_pairwise(|x| *x).unwrap().unwrap().sum, 0.0);
```

### Variance and correlation

These methods work on both `DataFrame` and `GroupBy`. Selectors return
`f64`. For the first three methods, the divisor is `n - ddof`. Pass 0 for
a population or 1 for a sample.

| Call | Computation |
| --- | --- |
| `variance_f64(ddof, value)` | Sum of squared deviations divided by the divisor. |
| `std_f64(ddof, value)` | Standard deviation, rescaled after taking the square root. |
| `covariance_f64(ddof, x, y)` | Sum of paired deviations' products divided by the divisor. |
| `corr_f64(x, y)` | Pearson correlation of paired observations. |

```rust
let points = DataFrame::new(vec![(1.0f64, 5.0f64), (2.0, 3.0), (3.0, 1.0)]);
assert_eq!(points.variance_f64(1, |p| p.0).unwrap(), Some(1.0));
assert_eq!(points.covariance_f64(1, |p| p.0, |p| p.1).unwrap(), Some(-2.0));
assert_eq!(points.corr_f64(|p| p.0, |p| p.1).unwrap(), Some(-1.0));
```

A table returns `Result<Option<f64>, FloatError>`. A group reduction
returns `Result<DataFrame<(K, Option<f64>)>, (K, FloatError)>` in key order.
An insufficient count (`n <= ddof`) gives `None`. Correlation gives `None`
for an empty input or a constant axis. A group with an undefined result
keeps its row. Nonfinite input is an error even for a small group.

The implementation centers and rescales the observations during a single
pass. Floating-point rounding can affect results near perfect correlation
or with extreme cancellation. Nonfinite results give `FloatError::Overflow`.

### Medians and quantiles

`median_f64(value)` returns the middle observation or the midpoint of the two middle observations. `quantiles_f64(probabilities, value)` sorts a copy of the selected values once and preserves the order and duplicates of the requests. For probability `q` and sample size `n`, it interpolates linearly at zero-based rank `(n - 1) * q`.

```rust
let df = DataFrame::new(vec![40.0f64, 0.0, 20.0, 10.0]);
let quartiles = df.quantiles_f64(&[0.25, 0.5, 0.75], |v| *v).unwrap().unwrap();
assert_eq!(quartiles, vec![7.5, 15.0, 25.0]);
assert_eq!(df.median_f64(|v| *v).unwrap(), Some(15.0));
```

On a table, the result is `Ok(Some(value))` or `Ok(None)` for empty input. On a `GroupBy`, both methods return a table of key and result pairs in key order. The median is an `f64`, and quantiles are a `Vec<f64>`. An empty request produces an empty vector per nonempty sample.

Probabilities outside `[0, 1]` and NaNs give `QuantileError::InvalidProbability(index)` before any row is read. Nonfinite observations give `QuantileError::NonFinite(key)`, with `()` for an ungrouped table.

### Checked group sums

Both methods below accumulate values in input order without storing groups of row references. They return `Ok(DataFrame<(K, i64)>)` in key order or `Err(SumOverflow(key))` at the first out-of-range addition. A later cancellation cannot undo that error.

| Method | Key | Implementation |
| --- | --- | --- |
| `df.group_sum(key, value)` | Any `K: Ord` | Update an ordered map in place. |
| `df.group_sum_i64(key, value)` | `i64` | Use ordered pages for nearby keys and a growing hash table for distant keys. |

Use `group_sum_i64` for signed integer IDs, including negative keys and widely spaced values. The first key sets the center of the page range. Each page holds 128 possible IDs and is allocated only when touched. Keys outside the range share a hash table whose capacity grows with the number of distinct keys. The result is always sorted, even when both storage methods are used.

Both selectors run once per visited row. A key whose values sum to zero still appears in the result. See the [grouping benchmarks](benches/README.md#integer-grouping) for timings at different key counts.

```rust
let readings = DataFrame::new(vec![(17i64, 4i64), (-2, 3), (17, -4)]);
let totals = readings.group_sum_i64(|row| row.0, |row| row.1).unwrap();
assert_eq!(totals.rows(), &[(-2, 3), (17, 0)]);
```

[Grouped query](examples/quickstart.rt) · [Aggregation tests](tests/group.rt)

### Spill grouped totals to disk

For a named CSV scan with one nullable Int64 key and a checked Int64
sum, [set a group budget in bytes](docs/spilling-groups.md) with
`Scan::sum_csv_spilling`. The scan manages its own scratch file.

Use `SpillRun` for nonnegative `u64` amounts grouped by a
`u64` key. Supply rows individually, for example from a typed batch.
The [warehouse example](examples/spill.rt) totals shipments with room
for two groups. Run it with `./run examples/spill.rt`.

1. Start with `SpillRun::new(groups)`. A zero budget gives
   `SpillError::ZeroBudget`. The budget counts groups in the active run.
2. Call `state.push(key, amount)` for each row. On success, keep the
   returned state and store the accompanying nonempty run before the
   next push. Adjacent equal keys share a slot. A smaller key or a new
   group beyond the budget closes the run. Each run has strictly
   increasing keys. `state.finish()` returns the last run or an empty
   vector for empty input.
3. Merge two runs with `SpillRun::merge(previous, left, right)`.
   Start with `previous = None`. Each head is `Some((key, total))` or
   `None` at end of input. On `Ok(Some(step))`, emit
   `(step.key, step.total)`, set `previous = Some(step.key)` and advance
   each input whose `step.left` or `step.right` flag is true. Equal heads
   advance together. `Ok(None)` ends the merge. Repeat in pairs until
   one run remains.

A key at or below the previous output gives `SpillError::Unsorted(key)`
before addition. Both push and merge return `SpillError::Overflow(key)`
when a total exceeds `u64::MAX`. If several keys overflow, which fails
first can depend on run boundaries and merge order.

`SpillRun::write_record(&mut writer, row)` writes two little-endian
words using `write_all`. Discard an incomplete output on error.
`SpillRun::decode_record(bytes)` requires exactly 16 bytes and returns
`SpillError::RecordSize(len)` otherwise. Check for a partial record at
EOF. The format has no checksum or record count.

The caller owns temporary files, cleanup and merge scheduling. Budget
separately for returned runs, vector capacity, input and I/O buffers.
The example rewrites a running total file on each spill. For many runs
use balanced passes to reduce I/O. Existing group and scan methods keep
their current memory behavior.

## Windows

### Row offsets and group transforms

Rows follow input order. Sort by time first when comparing successive events.
An offset of 1 looks back one row, −1 looks ahead and 0 selects the current
row. Missing neighbors give `None`.

| Call | Result at each input position |
| --- | --- |
| `df.shift(periods)`, `df.shift_by(periods, key)` | A borrowed row at the offset, optionally restricted to the same key. |
| `df.diff_i64(periods, value)`, `df.diff_i64_by(periods, key, value)` | The current `i64` value minus the shifted value. Subtraction widens to `i128` first. |
| `df.transform_by(key, reduce)` | Apply `reduce` to a slice of borrowed rows once per key in sorted key order. Clone its result into the original row positions. |

```rust
let readings = DataFrame::new(vec![("A", 8i64), ("B", 2), ("A", 5)]);
let change = readings.diff_i64_by(1, |r| r.0, |r| r.1);
assert_eq!(change.rows(), &[None, None, Some(-3)]);
let counts = readings.transform_by(|r| r.0, |group| group.len());
assert_eq!(counts.rows(), &[2, 1, 2]);
```

### Forward windows across batches

Use `ForwardWindow` with `DataFrame<(i64, i64, Option<i64>)>`
batches of group, order and reading. Keep the entire stream sorted by
`(group, order)`. Ties retain arrival order. Drive the state directly
outside a `Scan` plan.

1. Call `ForwardWindow::new(ahead, max_lookahead, max_rows)`. A request
   above `max_lookahead` gives `ForwardError::LookaheadLimit`.
2. For each batch, call `state.push(&batch)`. On success, keep the
   returned state and emit the accompanying `Vec<ForwardRow>` in order.
   A group change releases the previous group's remaining rows.
   `count()` tracks accepted rows and `pending()` counts the unresolved
   rows, at most `ahead` between batches.
3. After the last batch, emit `state.finish()` once to include the
   final group's partial windows.

Each output keeps the original group, order and value. Its `rows` counts
the current reading and up to `ahead` later readings in that group.
Missing readings occupy positions. The `maximum` ignores missing values
and is `None` if all are missing. The `lead` reads exactly `ahead` positions
later, or `None` beyond the group. Zero lookahead emits immediately.

For each row, `push` checks `RowLimit` before `Unsorted(index)`, where
the index is zero-based across batches. An error consumes the state and
returns no output from that push. See the [sensor example](examples/forward_window.rt)
for a two-row lookahead across a batch boundary.

### Cumulative and rolling calculations

Window methods read an `i64` or `u64` value per row in the current order. Sort by time first if the input is unsorted. Each result aligns with the corresponding input row.

| Call | Output |
| --- | --- |
| `df.cumulative_sum(value)` | Running `i128` total including the current row. |
| `df.rolling_sum(width, value)` | Trailing `i128` sum, or `None` until the window fills. |
| `df.rolling_mean(width, value)` | Trailing `f64` mean, or `None` until the window fills. |

The methods above take signed values. For unsigned inputs use `cumulative_sum_u64`, `rolling_sum_u64` or `rolling_mean_u64`. Unsigned totals use `u128` and means use `f64`.

All rolling methods return `Err(ZeroWindow)` for width zero. A width larger than the table yields an all-missing column.

```rust
let df = DataFrame::new(vec![1i64, 5, -3, 8]);
let means = df.rolling_mean(2, |n| *n).unwrap();
assert_eq!(means.rows(), &[None, Some(3.0), Some(1.0), Some(2.5)]);
```

### Fixed-width time series

`resample(width, timestamp, value)` returns one `TimeBucket` per occupied interval. Use any integer time unit, provided the positive `i64` width and timestamps use the same unit. The value selector returns `f64`.

```rust
let readings = DataFrame::new(vec![
    ("A", 14i64, 4.0f64),
    ("B", -1, 8.0),
    ("A", 10, 2.0),
    ("A", 20, 5.0),
]);
let buckets = readings.resample(10, |r| r.1, |r| r.2).unwrap();
assert_eq!(buckets.select(|b| b.start).rows(), &[-10i64, 10, 20]);

let sites = readings.group_by(|r| r.0);
let grouped = sites.resample(10, |r| r.1, |r| r.2).unwrap();
let (site, bucket) = &grouped.rows()[0];
assert_eq!(*site, "A");
assert_eq!((bucket.open, bucket.close, bucket.mean), (2.0, 4.0, 3.0));
```

Intervals start at multiples of `width`, include the left endpoint and exclude the right. With width 10, timestamp -1 goes in [-10, 0). Gaps produce no rows. Grouped results contain `(key, TimeBucket)` pairs in key order, then increasing start time.

`TimeBucket` holds `start`, `count`, `open`, `high`, `low`, `close`, `sum` and `mean`. Open and close use the earliest and latest readings. Equal timestamps retain input order. Sum and mean use the same compensated arithmetic as `describe_f64`.

| Error | Cause |
| --- | --- |
| `TimeError::InvalidWidth(width)` | Width is zero or negative, even on an empty table. |
| `TimeError::StartOverflow(key, timestamp)` | Rounding down would put the bucket start below `i64::MIN`. |
| `TimeError::Numeric(key, start, reason)` | The bucket contains a nonfinite reading or its running total overflows. The reason is a `FloatError`. |

The key is `()` for an ungrouped frame. A failure returns no partial table. The methods borrow the input and buffer only projected timestamp/value pairs for one group at a time.

### Exponentially weighted mean

Use `EwmMean` for one ordered stream of nullable
`Float64` measurements. Carry the returned state into the next batch.
Use a separate state for each independent stream.

```rust
use dataframe::EwmMean;

let initial = EwmMean::new(0.25, 2).unwrap();
let (a, first) = initial.update(&[None, Some(20.0), None]).unwrap();
assert_eq!(first, vec![None, None, None]);
let (b, second) = a.update(&[Some(8.0), Some(-3.0), None]).unwrap();
assert_eq!(second, vec![Some(17.0), Some(12.0), None]);
assert_eq!(b.count(), 3);
assert_eq!(b.mean(), Some(12.0));
```

Pass `batch.float64("reading")?` to `update` to borrow a named column,
or use `push(cell)` for a single row. Both return the next state and
the output. Each present value advances the count by one. The first
sets the mean. Each later value x gives (1 − α) × previous + α × x.
A null emits null and leaves the entire state unchanged. Decay counts
observations, so a long gap and a short gap have the same effect.

The minimum counts present values across batches. Before reaching it,
`mean()` and row outputs are `None` while the estimate accumulates.
After reaching it, `mean()` retains the latest estimate even on a null
row. An empty batch returns the same state and no rows. Both operations
take a copy of the starting state, so a failed batch returns no partial
output and leaves the checkpoint available for retry.

| `EwmError` | Cause |
| --- | --- |
| `InvalidAlpha` | α outside (0, 1], including NaN or infinity |
| `ZeroMinimum` | Requested minimum of zero |
| `NonFinite` | A present value is NaN or infinite |
| `CountOverflow` | The next count would exceed `usize::MAX` |
| `Overflow` | The computed estimate is non-finite |

At α = 1 each observation replaces the estimate. Otherwise the binary64
calculation interpolates from the nearer endpoint or weights opposite signs
separately to avoid an overflowing difference. Very small updates may round
away. The state uses constant space. Updating n rows takes O(n) work and
produces n nullable values. See the [batch-boundary tests](tests/ewm.rt)
and [direct geometric weights](tests/ewm_reference.py).

## Reshaping

`df.pivot(row_key, column_key, value)` returns a `Result<PivotTable<R, C, V>, DuplicateCell<R, C>>`. A repeated coordinate fails even if both values are equal. Aggregate repeated coordinates first if they should share a cell.

```rust
let df = DataFrame::new(vec![("a", 1, 7), ("a", 2, 0), ("b", 1, 3)]);
let wide = df.pivot(|r| r.0, |r| r.1, |r| r.2).unwrap();
assert_eq!(wide.columns(), &[1, 2]);
assert_eq!(wide.rows()[1], ("b", vec![Some(3), None]));
assert_eq!(wide.unpivot().rows(), df.rows());
```

Both axes are sorted by key. Each row contains the row key and one `Option<V>` per column. The table is dense, so memory grows with the product of the distinct key counts. `wide.unpivot()` consumes the table and emits observed cells in row-key then column-key order.

### Pivot named columns

`batch.pivot(key, variable, value, max_columns, max_cells)` borrows a
`RecordBatch` and returns `Result<RecordBatch, PivotError>`. For example,
the [meter log](examples/named_pivot.rt) uses
`log.pivot("site", "month", "litres", 13, 13_000)` for a spreadsheet
with one site column and up to twelve monthly columns.

The first column contains each distinct key once in ascending order.
Null keys form one group before other keys. Categorical keys follow
dictionary code order. Floating keys are unsupported. Each distinct
`Utf8` variable label becomes a column, sorted by label. Every output
measure keeps the value type. Absent coordinates and observed nulls
both give null cells. Empty input yields just the empty key column.

- `WidthExceeded` counts the key column too. `CellLimitExceeded` covers
  overflow or more than `max_cells` cells across all columns. Both
  checks precede dense allocation. Grouping uses space proportional
  to the input and variable-length values can use many bytes per cell.
- `DuplicateCell { row }` identifies the zero-based source row of a
  repeated coordinate, even when the earlier value is null. The check
  follows key order and then input order within each key.
- A null variable label gives `NullLabel`. `Batch` wraps lookup, type
  and schema errors, including empty headers and collisions with the
  key name.

### Unpivot named columns

`batch.unpivot(ids, measures, variable, value, max_cells)` borrows a
`RecordBatch` and returns `Result<RecordBatch, UnpivotError>`. Use a
slice of names for each of `ids` and `measures`. The [meter report](examples/unpivot.rt)
turns three monthly columns into `site`, `month` and `litres`.

The output contains one block per measure in the supplied order. Each
block contains every input row in order, including null measurements.
Identifier columns come first in the requested order. The `variable`
column holds the measure name as `Utf8`. The `value` column keeps the
measure type. You can omit identifiers by passing `&[]`.

- An empty measure list gives `UnpivotError::NoMeasures`.
- Before copying data, the method checks the output width, row count
  and cell product. Overflow or a cost above `max_cells` gives
  `UnpivotError::LimitExceeded`. Each measure costs
  `max(1, batch.len()) * (ids.len() + 2)` cells, so an empty batch
  still charges for its schema. Variable-length data can still use many bytes per cell.
- Select each input name at most once. Measures must have the same
  logical type, including timestamp unit and zone. Output names must be
  distinct and nonempty. `UnpivotError::Batch` wraps the corresponding
  `BatchError`, including `SchemaMismatch` for mixed measure types.

## Joins

Use `left_join` to attach right-hand data. Use `partition_by_key` for a membership test.

| Call | Output | Duplicate right key |
| --- | --- | --- |
| `left.left_join(&right, left_key, right_key)` | On success, one `(&T, Option<&R>)` per left row. Both input tables stay borrowed. | Returns `Err(DuplicateKey(key))` for the first repeat, including unused keys. |
| `left.partition_by_key(&right, left_key, right_key)` | A `KeyPartition` with `matched` and `unmatched` tables. Only the left input stays borrowed. | Counts as one match. |

Both preserve left order. Keys use `Ord`. For optional keys, `None` matches `None`. Strings compare without Unicode normalization.

[Left join](examples/sales.rt) · [Semi-join and anti-join](examples/balances.rt)

### Many-to-many joins

`left.join(&right, left_key, right_key, kind)` returns a `DataFrame<(Option<&T>, Option<&R>)>`. Each output pair borrows the original rows. Two left rows and three right rows with the same key produce six pairs. Use `left_join` when repeated right keys should be an error.

```rust
use dataframe::JoinKind;

let readings = DataFrame::new(vec![("A", 4), ("B", 7)]);
let labels = DataFrame::new(vec![("A", "outdoor"), ("A", "roof"), ("C", "desk")]);
let joined = readings.join(&labels, |r| r.0, |l| l.0, JoinKind::Full);
let pairs = joined.select(|(r, l)| (r.map(|row| row.1), l.map(|row| row.1)));
assert_eq!(pairs.rows(), &[
    (Some(4), Some("outdoor")), (Some(4), Some("roof")),
    (Some(7), None), (None, Some("desk")),
]);
```

| `JoinKind` | Output order |
| --- | --- |
| `Inner` | Matched left rows in input order, each paired with every match in right input order. |
| `Left` | As above, keeping unmatched left rows in place with a missing right side. |
| `Right` | Right rows in input order, each paired with every match in left input order or a missing left side. |
| `Full` | Left join order, then unmatched right rows in right input order. |

Both selectors must return the same ordered key type. Keys can borrow strings from the input rows or combine columns in tuples. An optional key of `None` matches another `None`.

### As-of joins

`left.asof_join(&right, left_time, right_time, strategy, tolerance)` aligns two tables sorted by nondecreasing `i64` timestamps. It returns one `(&T, Option<&R>)` per left row, in input order. Both inputs stay borrowed. The selectors must use the same time unit.

```rust
use dataframe::AsOfStrategy;

let events = DataFrame::new(vec![1i64, 5, 8, 12]);
let readings = DataFrame::new(vec![(4i64, 17), (4, 19), (10, 25)]);
let aligned = events.asof_join(
    &readings, |t| *t, |r| r.0, AsOfStrategy::Backward, Some(2),
).unwrap();
let values = aligned.select(|row| row.1.map(|r| r.1));
assert_eq!(values.rows(), &[None, Some(19), None, Some(25)]);
```

| `AsOfStrategy` | Right row selected |
| --- | --- |
| `Backward` | Last row at or before the left time. |
| `Forward` | First row at or after the left time. |
| `Nearest` | Closer of the two candidates. Equal distances favor backward, including exact duplicates. |

`Some(limit)` accepts distances up to and including `limit` as a `u64`. Use `Some(0)` for exact matches or `None` for unlimited distance. A missing candidate or one outside the limit gives `None`.

The join checks the right timestamps first, then the left, including unused tails. It stops at the first decrease. `AsOfError::UnsortedRight(i)` or `AsOfError::UnsortedLeft(i)` gives its zero-based position. Apart from your selectors, the join takes linear time in the combined row counts. It stores both timestamp columns, so extra space is also linear.

### Named joins

[Join nullable columns](docs/named-joins.md) on at least one key. Materialized joins return `Result<RecordBatch, JoinError>`. `join_on` and `join_with` borrow both tables.

| Call | Meaning |
| --- | --- |
| `left.join_on(&right, names, kind)` | Match each name in `&[&str]` to the same name on the right. |
| `left.join_with(&right, pairs, options)` | Match `&[(&str, &str)]` pairs of left and right key names. |
| `left.into_join_on(right, names, kind)`, `left.into_join_with(right, pairs, options)` | Consume both batches. Columns in output order can reuse their buffers. |
| `JoinOptions::new(kind)` | Choose `NamedJoin::Inner`, `Left`, `Right`, `Full`, `Semi` or `Anti`. |
| `.nulls_equal(bool)` | Default false. When true, null matches null in the same key position, [as in pandas](docs/named-joins.md#get-the-rows-of-a-pandas-merge). |
| `.suffix(text)` | Append `_right` by default to conflicting right names. |
| `.max_output_rows(n)` | Allow at most `n` result rows. Default 16,777,216. |

Each side must have distinct key names. Types must agree, except that
`Utf8` and `Categorical` compare by label. Floating signed zeros compare
equal and NaNs never match. Equal-name keys coalesce in the left type.
Unresolved name conflicts return `NameCollision` before matching.

Pair joins expand duplicates in left order, then right order within
each left row. Right and full joins append unmatched right rows. Absent
payloads are null. Semi and anti joins retain left rows once according
to membership. `OutputLimit(n)` returns no partial table.

`left.join_view_on(&right, names, kind)` and `left.join_view_with(&right,
pairs, options)` return `Result<JoinView, JoinError>`. An aligned result
can borrow both input buffers. A result that needs gathering owns
its columns. Inspect `is_borrowed()`, `columns()`, `column(name)`,
`int64(name)`, `len()` or `is_empty()`. `into_batch()` produces an
independent batch, copying any borrowed columns.

For one nullable Int64 key, [join with a bounded right index](docs/budget-join.md)
using `left.join_with_budget(&right, pairs, options, bytes, path)`. Inner,
left, semi and anti joins can spill automatically. The method returns
`Result<RecordBatch, BudgetJoinError>`.

### Reconcile indexes on disk

`SpillJoin::full(parts, rows, limit)` and
`SpillJoin::right(parts, rows, limit)` return
`Result<SpillJoin, SpillJoinError>`. Use one non-null `u64` key
and a strictly increasing `u64` row position per input. Each result
is a pair of optional original positions in [named join order](#named-joins).
Use those positions to fetch payloads. The [delivery example](examples/spill_join.rt)
uses three partitions and two records per page. Run it with
`./run examples/spill_join.rt`.

1. For each right row, append `(key, position)` to partition
   `state.partition(key)` and keep the original right input for replay.
   Both indexes use `key % parts` and preserve source order. Use the
   [16-byte record helpers](#spill-grouped-totals-to-disk).
2. For each left row, append its entry to the left index. Call
   `state.probe(key, position)` and read the corresponding right
   partition from the start. Pass each slice of at most `rows` entries
   to `probe.page(slice)`. On success, keep the new probe and emit
   the returned pairs in order. A hash collision produces no pair.
3. At partition EOF, even for an empty partition, call `probe.finish()`.
   Keep the returned join state and emit its optional pair. Only a full
   join emits a left row with no match.
4. Once all left rows succeed, replay the original right input in order.
   Call `state.unmatched(key, position)` for each right row. Repeat the
   page and finish calls with the corresponding **left** partition.
   Only finish emits a pair in this pass, once per unmatched right row.

`parts` and `rows` must be positive. A page over budget gives
`PageLimit(rows)` before looking at its entries. A misplaced key gives
`WrongPartition(key)`. Repeated or decreasing positions give
`Unsorted(position)`, including across pages of one probe. Starting
another left probe during replay gives `AlreadyFinishing`.
`state.remaining()` counts pairs still available across both passes.
A further pair gives `OutputLimit` and consumes the state. Earlier
output may already have been delivered. On any error or cancellation,
stop and discard temporary files and incomplete output.

The join keeps constant state plus at most one pair per page entry.
Budget separately for the input page, vector capacity, file handles,
I/O buffers and output storage. The caller must supply each complete
partition in order and detect short reads. Missing records cannot always
be detected from positions. A hot key can require repeated disk scans,
including a scan for each replayed row. Existing scans and `JoinIndex`
still use resident lookup tables.

#### Build partition files with a shared byte budget

Use one `SpillBuffer::new(parts, bytes)` per input, with the same
partition count as the join. Zero partitions give `NoPartitions`.
Fewer than 32 bytes give `TooSmall(bytes)`. The buffer reserves
`capacity() = min(bytes / 32, 65536)` slots across **all** partitions.
Each slot accounts for a 16-byte pair and up to 16 bytes of encoded
output, even if every key goes to one file. The delivery example reuses
a 64-byte allowance by finishing the right index before starting the left.

1. Call `buffer.push(key, position)` with positions strictly increasing
   across input batches. `Ok(true)` accepts the entry and fills the last
   slot. Drain now. A further push gives `Full` before checking order.
   With space available, a repeated or decreasing position gives
   `Unsorted(position)`. Neither error changes the buffer.
2. To drain a full or partial block, call `buffer.partition(part)` for
   each number in `0..parts`. Other numbers give `UnknownPartition(part)`.
   Append each nonempty byte vector with `write_all` and flush. Release
   that vector before requesting the next. The records match
   `SpillRun::write_record` in source order across arbitrary block splits.
3. Call `buffer.clear()` only after all partitions succeed. This keeps
   the last position for the next push. Drain the final partial block
   at EOF. On failure discard the temporary directory, including any
   replay file. Retrying a partially appended block can duplicate rows.

The encoder scans each block once per partition. The byte allowance
covers requested storage for entries and one encoded partition. Budget
separately for fixed state, allocator overhead or excess capacity, input
and probe pages, I/O buffers, and any output vectors retained together.
The caller owns file cleanup and must ensure each block is appended once.

### Align two batches on both axes

`left.align(&right, &["store", "month"])` returns
`Result<(RecordBatch, RecordBatch), JoinError>`. Both batches start with
the named keys in the supplied order and the left batch’s key types.
If the remaining column names agree in order, that order stays intact.
Otherwise the payload names form a union in ascending text order.
Each side keeps its own values and types, even for shared payload names.
A missing column gets the other side’s type and all nulls. Empty inputs
still contribute columns.

Identically typed, non-floating key sequences that agree position by
position keep their order and row count, including duplicates and nulls.
For example, two axes of `b, null, b` align to the same three rows.

If the axes differ, `align` sorts both full-join results by key in ascending
order with nulls first.
By default a key containing a null never matches in this join, even if
both sides have a null at the same position. Each matching left row pairs with every
matching right row in input order. Absent rows have nulls in all payload
columns on that side.

Use distinct non-floating keys. Empty key lists, unknown names and repeated
names return `JoinError::Batch` during projection, left before right.
For differing axes, key compatibility and the 16,777,216-row output
limit follow `join_on`. These checks precede sorting, so a join error
can precede the `JoinError::Batch` for an unsupported floating key.
[The alignment test](tests/align.rt) shows two payloads on rows
`b, a` and `c, b` aligned to `a, b, c`.

`align_left`, `align_right` and `align_inner` take the same arguments and
return the same pair of batches. Each mode selects rows and payload columns
together, and none of them sorts.

| Method | Row order when axes differ | Payload names and order |
| --- | --- | --- |
| `align_left` | Left rows, with repeated matches in right order | Left |
| `align_right` | Right rows, with repeated matches in left order | Right |
| `align_inner` | Matching left rows, with repeated matches in right order | Names on both sides, in left order |

For rows `b, a` and `c, b`, these give `b, a`, then `c, b`, then `b`.
Shared names keep each side's values and types. A column missing from one
side has the other side's type and all nulls. An inner alignment with no
shared payload returns just the keys.

Identical non-floating axes keep every row in place in all three modes,
including duplicates and null keys. On differing axes a null key is unmatched
by default. `align_left` and `align_right` keep it on the leading side,
and `align_inner` drops it.

To match null labels, pass `true` as the final
`nulls_equal` argument to `align_with_nulls`, `align_left_with_nulls`,
`align_right_with_nulls` or `align_inner_with_nulls`. Passing `false`
gives the corresponding default behavior. For example,
`left.align_inner_with_nulls(&right, &["id", "part"], true)` pairs
`(null, 2)` with `(null, 2)` but skips `(null, 1)` for that match.
On differing axes, two null labels on each side produce four pairs.
Identical non-floating axes still pair by position. On differing axes,
outer alignment puts nulls last when matching is enabled and first
otherwise. Floating-point NaN is not a null label. Floating keys remain
unsupported for sorted output.

`align_right` is `right.align_left(&left, keys)` with the two results
exchanged. Its keys therefore have the right batch's types, and it checks
the right batch's key names first. For differing axes, key compatibility
and the row limit follow `join_on`. These three methods always use join
matching for floating keys. NaN matches nothing. Two copies of the same
floating key on each side give four matches, even on identical inputs.

### Labeled series

`Series::new(values, index, name)` takes two typed columns. Labels stay in
order and may repeat or be null. A length mismatch returns
`SeriesError::LengthMismatch`, even when the value column has one row.
To use one value at every position, broadcast a typed scalar.

```rust
use dataframe::{Column, Scalar, Series, SeriesError};

let labels = Column::Utf8(vec![Some("b".into()), Some("a".into())]);
let scores = Series::broadcast(Scalar::Int64(Some(7)), labels, Some("score".into()));
assert_eq!(scores.get(0), Some(Scalar::Int64(Some(7))));
assert_eq!(scores.get(2), None);
assert_eq!(scores.item(), Err(SeriesError::NotSingleton(2)));

let frame = scores.into_frame("id").unwrap();
assert_eq!(frame.levels(), &["id".to_string()]);
assert_eq!(frame.batch().int64("score").unwrap(), &[Some(7), Some(7)]);
```

Use `index()`, `values()` and `name()` to borrow the original data.
For positions in `0..len()`, `get` returns a scalar even for a null.
For example, `item()` on a single missing Int64 returns
`Ok(Scalar::Int64(None))`. Empty and longer series return
`SeriesError::NotSingleton` with their length. Scalar access copies text
and binary values and decodes categories as UTF-8 labels.

`into_frame(index_name)` moves the original columns into an `IndexedBatch`
with the index first. The value column uses the series name or `"0"` when
unnamed. Empty or colliding column names return the usual `BatchError`.

### Arithmetic row labels

`RangeIndex` stores three signed 64-bit numbers. Use `until(stop)` for
labels starting at zero with step one, or `new(start, stop, step)` for
either direction. The stop is exclusive. A step pointing away from the
stop gives an empty index.

```rust
use dataframe::RangeIndex;

let labels = RangeIndex::new(5, -1, -2).unwrap();
assert_eq!(labels.len(), 3);
assert_eq!(labels.position(3), Some(1));
assert_eq!(labels.position(4), None);

let ascending = labels.slice(None, None, -1).unwrap();
assert_eq!(ascending.get(0), Some(1));
assert_eq!(ascending.get(1), Some(3));
assert_eq!(ascending.get(2), Some(5));
assert_eq!(ascending.get(3), None);
```

`get(usize)` reads a label by position. `position(i64)` finds the
zero-based position of an exact label. Both return `None` for a miss.
The index stands alone. For a named batch, use a position with
[`take`](#editing-batches-and-handling-nulls) or
[create an index from its columns](#slice-a-named-row-index).

`slice(start, stop, step)` accepts optional signed positions. Negative
positions count from the end and out-of-range positions are clipped.
Omitting both bounds selects the full extent in the requested direction.
On a reverse slice, `None` as the stop goes past the first row, while
`Some(-1)` stops before the last row. Inspect `start()`, `stop()` and
`step()` on the result. The exclusive stop is computed on the original
grid, so slicing `0, 2, 4` from `new(0, 5, 2)` with step one yields a
stop of 6.

A zero step returns `RangeIndexError::ZeroStep`. If any sliced boundary
or the new step falls outside `i64`, slicing returns
`RangeIndexError::Overflow` even if all selected labels fit. Counting,
lookup and slicing use constant space and time. The [caller](tests/range_index.rt)
checks an index with `usize::MAX` labels without collecting them.

### Slice a named row index

`with_index` takes ownership of a batch and records its level names in
the order given. The columns stay in their original positions. For
the [sales table](examples/reindex.rt), select all West rows with

```rust
use dataframe::{Column, RecordBatch};

let sales = RecordBatch::new(vec![
    ("store".into(), Column::Utf8(vec![Some("East".into()), Some("East".into()), Some("West".into())])),
    ("month".into(), Column::Int32(vec![Some(1), Some(2), Some(1)])),
    ("units".into(), Column::Int64(vec![Some(17), Some(21), Some(12)])),
]).unwrap();

let indexed = sales.with_index(&["store", "month"]).unwrap();
let west = indexed.slice_level("store", Column::Utf8(vec![Some("West".into())])).unwrap();
assert_eq!(west.levels(), &["month".to_string()]);
assert_eq!(west.batch().int32("month").unwrap(), &[Some(1)]);
assert_eq!(west.batch().int64("units").unwrap(), &[Some(12)]);
```

`IndexedBatch::slice_level` borrows the indexed batch. It removes the
selected column and its level name from the result. Any level can be
selected, and the others keep their relative order. Use `batch()` to
borrow the table or `into_batch()` to take it without index metadata.

Pass one cell of the matching type. Text can match a categorical label.
Null matches null and NaN never matches. Matching rows keep source order,
including duplicates. An absent label yields an empty table with the
remaining schema and level names.

An empty index list, a repeated name or an unknown column fails at
construction with `BatchError`. Selecting a non-index column returns
`LevelError::UnknownLevel`. Invalid label counts return `LabelLength`
and type mismatches return `Join`. Selecting the last level leaves an
empty level list if any data columns remain. Removing the only column
returns `LevelError::Batch(BatchError::NoColumns)`.
[Tests](tests/levels.rt) cover chained selections and errors.

### Reindex by named keys

`source.reindex(&requests, &["store", "month"])` borrows two
`RecordBatch` values and returns `Result<RecordBatch, ReindexError>`.
Pass one or more distinct names. Only those columns of `requests`
participate. The output starts with the requested keys in the given
column order and types, followed by all other source columns in source
order. It has one row per request, including repetitions. Absent keys
give nulls in every source value column.

The [sales example](examples/reindex.rt) requests West in January,
West in February, East in February, then West in January again. The
units are `12, null, 21, 12`. [The reference test](tests/reindex.rt)
compares nullable lookups with a linear search.

Null matches null in the same key position. Signed zeros match.
A key containing NaN never matches, even another NaN, so repeated NaNs
do not count as duplicates. Text and categories compare by label.
Other key types must agree.

Validation runs in this order, even if there are no requests.

1. Project the source keys. Invalid names or an empty key list give
   `ReindexError::Source(BatchError)`.
2. Reject any repeated matching source key with `DuplicateSource`,
   even when absent from the requests. The check joins the source keys
   to themselves with an output cap of one row per source row in total.
3. Project the request keys, reporting `Request(BatchError)` on failure.
4. Match requests to the source. Join failures, including incompatible
   key types, give `Join(JoinError)`. The output cap is the request count.

### Grouped as-of joins

[Match by key and time](docs/asof.md) with
`left.asof_join_by(&right, keys, time, strategy, tolerance)` or
`left.into_asof_join_by(right, keys, time, strategy, tolerance)`.
Both return `Result<RecordBatch, GroupAsOfError>`. The consuming
version moves left columns. Supply `&[&str]` keys, a clock name,
`AsOfStrategy` and an inclusive `Option<u64>` distance in clock units.

- Both clocks must be the same `Int32`, `Int64`, `Date32` or `Timestamp`
  type, sorted in nondecreasing order within each key. Empty keys
  mean one global timeline. Floating-point partition keys are unsupported.
  Text and categorical keys compare by label. Null keys never match.
- `Backward` selects the last eligible row. `Forward` selects the first.
  `Nearest` chooses the closer one and breaks equal distances backward.
  Unmatched rows get null payloads. Right keys and time are omitted.
  Conflicting payloads receive `_right`.
- `GroupAsOf::new(right, keys, time, strategy, tolerance)` builds a
  reusable right index. `update(left)` consumes one left batch and
  returns one batch. Clones share the right index and have independent
  cursors. `NullLeft`, `NullRight`, `UnsortedLeft` and `UnsortedRight`
  carry zero-based side-relative row numbers across batches. A failed
  cursor returns `Failed` on subsequent updates. Schema errors include
  `Join`, `InvalidTime` and `UnsupportedKey`.

## Typed columns

A `RecordBatch` owns one nullable vector per column. Names must be unique and nonempty. Supply at least one column and give every column the same number of rows. Zero rows are valid.

```rust
use dataframe::{Column, RecordBatch};

let frame = DataFrame::new(vec![(7i64, true), (8, false), (9, true)]);
let batch = RecordBatch::new(vec![
    ("id".to_string(), Column::from(frame.select(|row| Some(row.0)))),
    ("keep".to_string(), Column::from(frame.select(|row| Some(row.1)))),
    ("x".to_string(), Column::Float64(vec![Some(1.5), Some(0.0), None])),
]).unwrap();

let kept = batch.filter(batch.boolean("keep").unwrap()).unwrap();
let ids = kept.int64("id").unwrap();
let x = kept.float64("x").unwrap();
let rows = kept.to_frame(|i| (ids[i], x[i]));
assert_eq!(rows.rows(), &[(Some(7), Some(1.5)), (Some(9), None)]);
assert_eq!(kept.describe_f64("x").unwrap().unwrap().count, 1);
```

Flat columns store a `Vec<Option<T>>` and expose a borrowed slice. A categorical column exposes its dictionary and nullable codes. Lookup errors distinguish an unknown column from a type mismatch.

| Column | Value type | Accessor | Parquet representation |
| --- | --- | --- | --- |
| `Int32` | `i32` | `int32(name)` | INT32 |
| `Int64` | `i64` | `int64(name)` | INT64 |
| `Float32` | `f32` | `float32(name)` | FLOAT |
| `Float64` | `f64` | `float64(name)` | DOUBLE |
| `Boolean` | `bool` | `boolean(name)` | BOOLEAN |
| `Binary` | `Vec<u8>` | `binary(name)` | BYTE_ARRAY without a logical type |
| `Utf8` | `String` | `utf8(name)` | BYTE_ARRAY with a string annotation |
| `Categorical` | `Categorical` | `categorical(name)` | Logical strings, read as `Utf8` |
| `Date32` | `i32` epoch day | `date32(name)` | INT32 with DATE |
| `Timestamp` | `i64` ticks | `timestamp(name)` also returns unit and zone | INT64 with TIMESTAMP |

- Use `len()`, `is_empty()` and `null_count()` on a column.
- A batch exposes `len()` and `is_empty()` for rows. `columns()` borrows the named columns in order, `column(name)` returns an optional reference and `into_columns()` takes ownership.
- `project(&["x", "id"])` copies columns in the requested order. `into_project(names)` consumes the batch and moves the selected buffers. File scans use this form. `slice(start, len)` copies up to `len` rows. `filter(mask)` requires one entry per row and keeps only `Some(true)`.
- `describe_i32`, `describe_i64`, `describe_f32` and `describe_f64` compact non-null values before computing the same summaries as `DataFrame`. Empty and all-null columns yield `Ok(None)`. Integer totals use `i128`. Float32 values widen to `f64` before aggregation. Float errors propagate through `BatchError::Float`.
- `Column::from` moves a single nullable frame's vector into a column. `to_frame` calls the row constructor once for each valid index. Borrow text with `names[i].as_deref()` to avoid cloning strings.

### Fixed-scale decimals

Use `DecimalType::new(precision, scale)`
to declare the total number of digits (1 to 18) and the number of
fractional digits (0 to precision). At scale two, 125 minor units mean
1.25. Both signs allow magnitudes strictly below ten to the power of
the precision. The sign takes no digit.

```rust
use dataframe::{DecimalColumn, DecimalError, DecimalParseError, DecimalType};

let cents = DecimalType::new(5, 2).unwrap();
let mut prices = DecimalColumn::new(cents);
prices.push_text(Some("1.25")).unwrap();
prices.push_text(None).unwrap();
assert_eq!(prices.push_text(Some("1.250")), Err(DecimalParseError::Fraction));
assert_eq!(prices.push_units(Some(100000)), Err(DecimalError::Overflow));
assert_eq!(prices.units(), &[Some(125), None]);

let price = cents.amount(125).unwrap();
let discount = cents.parse("-0.3").unwrap();
assert_eq!(price.checked_add(discount).unwrap().units(), 95);
assert_eq!(String::from_utf8(discount.to_ascii()).unwrap(), "-0.30");
```

`DecimalColumn` stores nullable `i64` minor units. Its `dtype()` preserves
precision and scale even when every row is null. `push_units` checks
each coefficient before appending it. `checked_add` requires equal
precision and scale and returns `DecimalError::TypeMismatch` if either
differs. An out-of-range sum returns `DecimalError::Overflow`.

For decimal text, use `parse` for one amount or `push_text` for a column.
Write an optional `+` or `-`, one or more ASCII digits and optionally a
point followed by one or more digits. Leading zeros are allowed. Missing
fractional places are padded with zeros. Signed zero becomes zero.

Reading left to right, the first malformed byte or missing digit gives
`Syntax`. The first excess fractional digit gives `Fraction`, even for
a zero. The parser checks `Overflow` last. It never rounds, trims spaces
or accepts exponents. On error the column stays unchanged. Pass `None`
for a null. An empty string gives `Syntax`. The
[CSV sales ledger](examples/sales_ledger.rt) maps blank amounts to
pending sales and reports fractional cents with the CSV record number.

`Decimal::to_ascii()` returns a byte vector with exactly the declared
number of fractional digits. A scale of zero omits the point. Parsing
those bytes as text with the same declaration recovers the amount.
The ledger example writes these amounts with `CsvTable::to_csv` and
checks the receipt names, null rows and coefficients on reimport.

To import an integer ledger, pass each entry from
`batch.int64("cents")?` to `push_units` with the source's declared
scale. This keeps every digit without converting through floating
point. Keep the declaration alongside the data when exporting the
coefficients. `RecordBatch` and `CompactBatch` have no flat decimal
column. For a list of amounts, the [fees example](docs/columnar.md#move-exact-fees-between-formats)
moves a value above 2⁵³ cents through JSON Lines, Arrow IPC and Parquet.
For standalone amounts see the [ledger example](tests/decimal.rt).

### Lists and structs

For exchange, a list with nullable Int64, Float64 or Utf8 items
can travel through [JSON Lines](docs/jsonl_list_types.md),
[Arrow IPC](docs/arrow_list_types.md) or [Parquet](docs/parquet_list_types.md).
The typed readers require the element type. The writers use the flat
child column's type. See each guide for null parents with hidden items,
limits on encoded data and restrictions on floating-point values.
For other layouts choose the dedicated reader and writer.

| Layout | JSON Lines | Arrow IPC | Parquet |
| --- | --- | --- | --- |
| One list of exact amounts | [Declared decimals](docs/jsonl_list_types.md#exact-decimal-lists) | [Decimal64](docs/arrow_decimal_lists.md) | [INT64 with DECIMAL, precision 10–18](docs/parquet_list_types.md#exact-decimal-lists) |
| Two list levels | [Int64, Float64, Utf8](docs/jsonl_list_types.md#two-list-levels) | [Int64, Float64, Utf8](docs/arrow_list_layers.md) | [Nullable Int64](docs/parquet_list_types.md#two-list-levels) |
| Nullable record with flat children | [Declared fields](docs/jsonl_structs.md) | [Ordered fields](docs/arrow_structs.md) | [Project selected children](docs/parquet_structs.md) |

A missing record and a present record with all fields null are different
rows. IPC preserves child values hidden by a null record. JSON refuses
to discard them and Parquet omits them. See the format guides for
the corresponding list rules and limits.

Use `NestedColumn` alongside a batch when
each row holds a list or a record. Start with `NestedColumn::flat(column)`
for one expanded `Column`, or `NestedColumn::structure(fields, validity)`
for a struct. Build the fields with `RecordBatch::new` so names are
nonempty and unique, and every field has the same row count. Each
struct row takes one validity flag, independent of nulls in its fields.

This example groups four line items into three orders. The second
order is empty. The third is null and still owns one stored item.

```rust
use dataframe::{Column, NestedColumn, RecordBatch};

let items = RecordBatch::new(vec![
    ("sku".to_string(), Column::Int64(vec![Some(8), Some(3), Some(2), Some(9)])),
    ("qty".to_string(), Column::Int32(vec![Some(4), None, Some(1), Some(5)])),
]).unwrap();
let mut orders = NestedColumn::structure(items, vec![true, true, false, true]).unwrap();
orders.wrap_list(vec![0, 3, 3, 4], vec![true, true, false]).unwrap();

let lists = &orders.levels()[0];
assert_eq!(lists.range(0), Ok(Some((0, 3))));
assert_eq!(lists.range(1), Ok(Some((3, 3))));
assert_eq!(lists.range(2), Ok(None));
let (fields, present) = orders.struct_values().unwrap();
assert!(!present[2]);
assert_eq!(fields.int64("sku").unwrap()[3], Some(9));
```

Each `wrap_list(offsets, validity)` adds one outer level. Start at zero,
supply one nondecreasing end offset per flag and finish at the current
`len()`. For zero rows use `[0]` and no flags. A failed call leaves the
column unchanged. A struct counts as one level toward the depth limit
of 16. Nesting a list checks only the new level.

`levels()` runs from innermost to outermost. To read a row, start at
the last level and follow each half-open `range` inward. A null stops
the traversal, while an out-of-bounds row returns `NestedError::Row`.
`offsets()`, `validity()`, `flat_values()` and `struct_values()` expose
physical storage, including values beneath null parents. Apply every
ancestor flag before using a field. The [shipment totals](tests/nested.rt)
example shows how to skip masked items.

Struct fields are flat. Lists may contain lists, structs or flat values.
Nested columns sit alongside the flat batch. They have no compact layout.
To import a single list field from an IPC stream or file, see
[Reading a list column](#reading-a-list-column).

### Correlation matrices

Use `RecordBatch::correlations(names)` to compare
nullable numeric columns. The matrix follows the requested order. Repeating
a name repeats its position. Each entry uses only rows in which **both**
coordinates are present, so two entries can have different sample sizes.

```rust
use dataframe::{Column, RecordBatch};

let batch = RecordBatch::new(vec![
    ("x".to_string(), Column::Int32(vec![Some(1), Some(2), None, Some(4)])),
    ("y".to_string(), Column::Float64(vec![Some(6.0), None, Some(2.0), Some(0.0)])),
]).unwrap();
let matrix = batch.correlations(&["x", "y"]).unwrap();
let xy = matrix.get(0, 1).unwrap();
assert_eq!(xy.count, 2);
assert_eq!(xy.coefficient, Some(-1.0));
assert_eq!(matrix.get(0, 0).unwrap().count, 3);
```

`CorrelationMatrix::dimension()` gives the selection length. Zero-based
`get(i, j)` returns `None` for an invalid index. Both index orders read
the same stored `Correlation`. With fewer than two complete pairs or a
constant coordinate among the retained pairs, `coefficient` is `None`
and `count` still reports the sample size. A zero-row batch is valid.
Pairwise deletion can produce a matrix that is not positive semidefinite.

Selection and integer checks run in name order before any reductions.
`Int32`, `Int64`, `Float32` and `Float64` are supported. Integers outside
the inclusive interval [−2⁵³, 2⁵³] are rejected even if an individual
value happens to be representable. This avoids silently merging adjacent
integers during conversion. A floating column may already have lost
precision before it reached the batch.

| `CorrelationError` | Cause |
| --- | --- |
| `EmptySelection` | No names supplied |
| `UnknownColumn(name)` | Name missing from the batch |
| `NonNumeric(name)` | Unsupported type, including dates or timestamps |
| `IntegerPrecision(name)` | Integer outside the consecutive exact range |
| `Float(FloatError::NonFinite)` | A selected column contains NaN or infinity, including a row whose other coordinates are null |
| `Float(FloatError::Overflow)` | The count or coefficient cannot be represented |

The computation uses the same centered, independently rescaled Welford
updates as `corr_f64`, visiting retained pairs in row order. Finite results
are clipped to [−1, 1] to correct rounding near the endpoints. The missing
and constant cases follow the Pearson definition in Statistics. Floating
results can differ with reduction order. For n rows and p selected names,
the reductions take O(np²) time. Converted columns and the packed upper
triangle require O(np + p²) storage. See the
[90-digit reference](tests/correlations_reference.py) and
[mixed-column tests](tests/correlations.rt).

### Sorting a batch

Use `batch.sort_by("customer")` for ascending
order with nulls first, or `batch.sort_by_descending("total")` for
descending order with nulls last. Both return
`Result<RecordBatch, BatchError>` and leave the input unchanged.

For several keys, import `dataframe::SortKey` and call
`batch.sort_by_many(&[SortKey::Desc("total"), SortKey::Asc("customer")])`.
This returns the same result type. The first key sets the order and
each subsequent key breaks ties. By default, nulls come first for
`Asc` and last for `Desc`.

To choose null placement independently for each key, import
`dataframe::Nulls` and pass pairs to `batch.sort_by_many_with_nulls`.
The [ticket queue](examples/tickets.rt) uses
`(SortKey::Asc("days_left"), Nulls::Last)` followed by
`(SortKey::Desc("priority"), Nulls::First)`. Tickets without a deadline
come last. Within each deadline, missing priorities come first.

Two nulls tie, so the next key can still decide their order. Complete
ties keep their input order. Repeating a name has no effect. An empty
key list keeps the original order.

The [sorting contract](specs/Sorting.antt) requires a stable permutation
of row indices for each key, from the last key back to the first. The
batch is gathered once in the resulting order. Names, types and
categorical dictionaries stay intact.

| Key type | Ascending order |
| --- | --- |
| `Int32`, `Int64`, `Date32`, `Timestamp` | Increasing stored value |
| `Boolean` | False before true |
| `Utf8`, `Binary` | Lexicographic byte order |
| `Categorical` | Lexicographic order of the decoded labels |

Validation reports the first invalid key from left to right, even on an
empty batch. A missing name gives `BatchError::UnknownColumn`. A `Float32`
or `Float64` key gives `BatchError::TypeMismatch` with the expected type
`"non-floating key"`. A sort by another key preserves floating columns.
See the [ranked report](docs/reports.md#break-ties-with-another-column).

### Group ranks within a batch

Pass a group column and an order column. Positions
start at one within each group. Results follow input row order and the
batch stays unchanged. Minimum and dense ranks return
`Result<Vec<usize>, BatchError>`. Average ranks return
`Result<Vec<f64>, BatchError>` so a tie can fall between two places.

| Call | What counts toward a row's rank | Ranks for 62, 62, 70, 85 |
| --- | --- | --- |
| `batch.group_min_rank(key, order)` | Every row in the group with a smaller order value. Ties share their first position, as in SQL `RANK()`. | 1, 1, 3, 4 |
| `batch.group_dense_rank(key, order)` | Each distinct smaller order value in the group. Ties leave no gaps. | 1, 1, 2, 3 |
| `batch.group_average_rank(key, order)` | The mean of all positions occupied by equal order values in the group. | 1.5, 1.5, 3, 4 |

See the [lap times example](docs/windows.md#rank-lap-times-within-each-heat).

Null keys form one group. Order values follow the [ascending sort
rules](#sorting-a-batch). Categories sort by label. Nulls tie before all
present values, so two nulls receive average rank 1.5. Using the same
column twice ties the whole group. A group of size `n` then has minimum
and dense rank one and average rank `(n + 1) / 2`.
Each call ranks a complete batch, with no history across calls.

Even for an empty batch, both names are resolved in argument order before
checking their types in the same order. A missing name gives
`BatchError::UnknownColumn`. Either floating type gives
`BatchError::TypeMismatch` with the expected type `"non-floating key"`.
A valid empty batch returns an empty vector.

### Group ranks across batches

Use `GroupRanks::new(key, order, max_rows)` when
a group can recur in later batches. Pass each owned `RecordBatch` to
`update` in input order. The state keeps the two named columns, or one
when they coincide. Other columns can change. The selected types must
stay the same, even for empty batches. Categorical codes may differ.

| Call | Result |
| --- | --- |
| `state.update(batch)` | `Result<(), RankError>` |
| `state.buffered_rows()` | Number of rows retained across all batches |
| `state.finish_dense()` | `Result<Vec<usize>, RankError>` |
| `state.finish_min()` | `Result<Vec<usize>, RankError>` |
| `state.finish_average()` | `Result<Vec<f64>, RankError>` |

Each finish consumes the state and returns one rank per row in arrival
order. The [batch ranking rules](#group-ranks-within-a-batch) apply to
the complete input. Finishing without an update gives an empty vector.
With no batch there are no column names to validate.

The row limit is checked before resolving names or appending a batch.
Exceeding it gives `RankError::RowLimit(max_rows)`. Other batch failures
give `RankError::Batch(error)`. A failed update releases all held rows.
Later updates and finish return `RankError::Failed`. The row limit does
not bound bytes in strings or binary values. See the
[two-file visitor](examples/rank_stream.rt) for error handling.

### Editing batches and handling nulls

| Call | Behavior |
| --- | --- |
| `batch.with_column(name, column)` | Consume the batch. Append a new name or replace a column at its current position. The type may change. The length must match. |
| `batch.rename(old, new)` | Consume the batch and rename a field in place. Renaming a field to itself succeeds. Names must remain nonempty and unique. |
| `batch.concat(other)` | Consume two batches and append rows. Names, order and types must agree even for empty batches. Mismatches return `BatchError::SchemaMismatch`. |
| `batch.concat_promoting(other)` | Consume both batches and append rows. Mix `Int32` with `Int64` to get `Int64`, or `Float32` with `Float64` to get `Float64`, in either order. |
| `batch.take(indices)` | Copy rows in the given order. Repeated positions are valid. An invalid position gives `IndexOutOfBounds { index, len }`. |
| `batch.null_counts()` | Return borrowed names and missing counts in schema order. |
| `batch.drop_nulls(names)` | Keep all columns but remove rows missing any named value. An empty list checks every column. Duplicate and unknown names are errors. |
| `column.is_null()`, `column.is_not_null()` | Return a filter mask, with one present Boolean per value. NaN is present. |
| `column.forward_fill()`, `column.backward_fill()` | Copy a column, filling gaps from the previous or next present value. Gaps without such a neighbor remain null. |

The [meter example](examples/meter_totals.rt) uses `concat_promoting`
when a counter changes width between months. The method checks the number
of columns first, then compares names and types from left to right, even
for empty batches. Equal types keep their width. The result keeps all
rows from the first batch followed by all rows from the second, including
nulls. Floating-point widening preserves finite values exactly. NaN
payload bits are unspecified.

Other type differences, including integer and float pairs or different
timestamp units, return `BatchError::SchemaMismatch`. Names must match
in order. Both methods merge categorical dictionaries using their labels.

See [cleaning a batch](docs/columnar.md#clean-and-combine-batches) for a complete example.

## Column selectors

[Selector examples](docs/selectors.md) show how to combine name and
type tests. `selector.names(&batch)` returns borrowed column names.
`batch.select_by(&selector)` copies the matching columns. For a deferred
projection use `scan.select_by(selector)`.

| Selector | Matches |
| --- | --- |
| `Selector::all()` | Every column |
| `Selector::named(name)` | One required, exact name |
| `starts_with(s)`, `ends_with(s)`, `contains(s)` | Literal case-sensitive name patterns |
| `of_type(ty)` | An exact `DataType`, including timestamp unit and zone |
| `integer()`, `float()`, `numeric()` | Signed integers, floats or both |
| `text()`, `temporal()` | Strings and categories, or dates and timestamps |
| `a.and(b)`, `a.or(b)`, `a.exclude(b)` | Intersection, union or difference |

`Column::data_type()` returns the logical `DataType`. Its variants match
the [column types](#typed-columns) without their values. Selectors keep
schema order and emit a column at most once. An absent explicit name
returns `BatchError::UnknownColumn`, even in a union. An empty result
returns `BatchError::NoColumns`. A scan resolves each selector once per
execution, after earlier operations and before Parquet input pruning.

## Named column expressions

Build an `Expr` with `dataframe::col(name)` or a literal from `dataframe::expr`.
Each method consumes the expression and returns another. Clone an expression
to branch from it. Evaluation is eager and the same expression can run on
multiple batches. See the [station report](docs/expressions.md).

| Call | Behavior |
| --- | --- |
| `batch.eval(&expr)` | Evaluate to a nullable `Column` with one entry per row. |
| `batch.with_expr(name, &expr)` | Consume the batch and append or replace a column using its original schema. |
| `batch.filter_expr(&expr)` | Keep rows whose Boolean result is `Some(true)`. |
| `lit_i32`, `lit_i64`, `lit_f32`, `lit_f64`, `lit_bool`, `lit_utf8` | Broadcast a scalar to the batch length. |
| `lit_date32(days)`, `lit_timestamp(unit, zone, ticks)` | Broadcast a date or timestamp with an explicit type. |
| `add`, `sub`, `mul`, `div` | Combine equal numeric types. Integer division truncates toward zero. |
| `eq`, `ne` | Compare equal types or compare `Utf8` and `Categorical` by label. Null on either side gives null. |
| `lt`, `le`, `gt`, `ge` | Compare numbers of the same type, two dates or timestamps of identical unit and zone. |
| `cast(target)` | Convert to `NumericType::Int32`, `Int64`, `Float32` or `Float64`. |
| `bucket(period)` | Convert a date or timestamp to the first epoch day of its calendar period as `Int64`. |

Nulls propagate through arithmetic and comparisons. Floating-point operands must be finite
even if the other operand is null. Converting to an integer truncates toward
zero and checks the truncated value. A floating-point target can round.
Empty batches still check names and types.

Evaluation returns `Result<_, ExprError>`. Errors include `UnknownColumn(name)`,
`TypeMismatch`, `Batch(BatchError)`, and the zero-based row errors
`Overflow`, `DivisionByZero`, `NonFinite` and `CastOutOfRange`.
Both signs of floating-point zero count as zero divisors.

### Conditions and missing values

| Expression | Result |
| --- | --- |
| `value.is_null()`, `value.is_not_null()` | A Boolean mask with no null entries |
| `value.fill_null(replacement)` | Replace missing values from the corresponding row of the replacement |
| `a.and(b)` | False if either operand is false, true if both are true, otherwise null |
| `a.or(b)` | True if either operand is true, false if both are false, otherwise null |
| `a.not()` | Reverse true and false, preserving null |
| `condition.if_else(yes, no)` | Take `yes` for true and `no` for false or null |

[Compound predicates](docs/expressions.md#combine-conditions)
accept Boolean operands. Both sides of `and` and `or` evaluate in order.
A filter keeps only true results.

[Conditional expressions](docs/selectors.md#fill-gaps-from-a-backup-column)
broadcast literals. The condition must be Boolean. Both value operands
must have the same logical type, including the unit and zone of timestamps.
Categorical operands may have different dictionaries. Mixing categorical
and `Utf8` values requires an explicit conversion. Both operands evaluate
eagerly, in order, even when one supplies no output values.

### Text and categories

[Text examples](docs/text.md) cover nulls, repeated labels and Unicode.

| Expression on `Utf8` or `Categorical` | Result |
| --- | --- |
| `starts_with(s)`, `contains(s)`, `ends_with(s)` | Nullable Boolean. Literal, case-sensitive matches. An empty pattern matches any present string. |
| `trim()`, `lowercase()`, `uppercase()` | Unicode whitespace trimming or locale-independent case conversion. |
| `strip_prefix(s)`, `strip_suffix(s)` | Remove one match at the specified end. Leave other strings unchanged. |
| `replace(from, to)` | Replace all non-overlapping literal matches. An empty pattern matches at each character boundary, including both ends. |
| `len_chars()`, `len_bytes()` | `Int64` count of Unicode scalar values or UTF-8 bytes. |
| `categorize()`, `to_utf8()` | Encode labels as a `Categorical` or expand them to `Utf8`. |

String transformations preserve the input type. On categories, they
transform the dictionary and merge labels that become equal. Nulls
propagate. Comparisons do not normalize Unicode.

`batch.categorize(name)` consumes the batch and encodes a text column.
`Categorical::try_encode(&values)` assigns `u32` codes in first-seen order.
It returns `BatchError::TooManyCategories` above 2³² labels. The convenience
constructor `Categorical::encode(&values)` panics at that bound.
`Categorical::from_codes(labels, codes)` takes owned strings and nullable
codes, merges duplicate labels and rejects out-of-range indices with
`BatchError::IndexOutOfBounds`. Borrow `labels()` or `codes()`, use
`len()` and `is_empty()` for rows, or call `decode()` for owned strings.
`get(row)` borrows a label and returns `None` for null or out of range.

### Named group reductions

`batch.group_sum(key, value)` and `batch.group_mean(key, value)` take two
distinct column names and return `Result<RecordBatch, BatchError>`. The
result retains both names, key first. Any non-floating column can be the
key. Groups follow first appearance, including one group for null keys.
Null values are skipped. A group with no present values has a null result.

Integer sums produce `Int64` and report `SumOverflow { name, row }` at the
first prefix outside the signed 64-bit range. Integer means use a wider
`i128` total. Floating-point sums and all means produce `Float64`.
Floating inputs use compensated summation and can return `BatchError::Float`.

## Grouped reports

For a slice of batches, call
[`GroupReport::aggregate_batches(batches, keys, aggs, filter)`](docs/reports.md#group-in-memory-batches)
in 0.5.0. It takes `&[RecordBatch]`, `&[&str]`, `&[Agg]` and
`Option<&Expr>` and returns `Result<RecordBatch, ScanError>`. Pass `None`
to keep all rows. With `Some(&expr)`, only true rows reach the report.

[`GroupReport::aggregate_expr_batches(batches, keys, aggs, name, expr, filter, limit)`](docs/reports.md#share-a-calculated-column)
takes a `Vec<RecordBatch>` and shares the column computed by `expr: &Expr`
under `name: &str` with the filter, keys and aggregates. The `usize` limit
counts rows after filtering across batches. The return type and remaining
arguments match `aggregate_batches`.

Both calls validate the request first, then process one batch at a
time and stop at the first error. `ScanError::Expr` reports expression errors
within the current batch. `ScanError::Report` wraps the report errors
below, with row numbers across the retained rows. No input batches give
`ReportError::NoBatches` for a valid request. A typed batch that keeps
zero rows still binds the input types.

For batches that arrive over time, construct a
[report](docs/reports.md#add-batches-directly) with
`GroupReport::new(keys, aggs)`, call `update(&batch)` for each input and
consume it with `finish()`. All three interfaces use the same grouping rules.

Keys and aggregate output names must be nonempty and unique in the
output. Supply at least one key and one aggregate. Keys may have any
non-floating type, including categories.
The first update binds referenced columns by name and type. Other columns
and input order may differ between batches.

| Aggregate | Inputs | Output |
| --- | --- | --- |
| `Agg::size(alias)` | All rows | `Int64` row count |
| `Agg::count(name, alias)` | Any column | `Int64` count of present values |
| `Agg::sum(name, alias)`, `min`, `max` | Integers or floats | `Int64` for integers, `Float64` for floats |
| `Agg::mean(name, alias)` | Integers or floats | `Float64`, using the total and valid count across batches |

The result lists key columns first and aliases in declaration order.
Groups follow first appearance. Null keys at corresponding positions
match. Numeric reductions skip nulls and return null for a group with
no present values. Integer sums check every prefix for `i64` overflow.
Integer means use `i128` totals. Floating sums use compensation.

`ReportError` distinguishes invalid names, missing inputs, type errors,
schema changes, count overflow and batch errors. `Overflow` and `NonFinite`
include the aggregate alias and zero-based row across updates. An update
error invalidates the report. Later calls return `Failed`. Without an
update, `finish` returns `NoBatches`. One typed empty batch suffices for
a typed empty result.

## Grouped windows

Create `GroupWindow::new(keys, windows)` and pass each owned batch to
`update(batch)`. The result contains all input rows and columns followed
by one new column per window, in declaration order. See [examples](docs/windows.md).

| Constructor | Behavior | Result type |
| --- | --- | --- |
| `Window::lag(name, offset, alias)` | Return the value that many rows earlier within the group. Missing history gives null. Zero returns the current value. | Same as input |
| `Window::cumulative_sum(name, alias)` | Add each present numeric value. A missing row emits null and leaves the total unchanged. | `Int64` or `Float64` |
| `Window::rolling_mean(name, width, alias)` | Average present numeric values over the last `width` positions including this row. Partial frames are valid. No present values gives null. | `Float64` |

The first update binds the input types even when empty. Keys must be
distinct non-floating columns. Null keys group together in corresponding
positions. Category keys and lagged categories use labels across dictionaries.
Every operation reads the original batch. Supply at least one key and one
window. Use distinct aliases absent from the input, and positive rolling
widths. Chain two `Scan::window` calls to reference the first set of outputs.

Integer cumulative sums check each prefix for signed 64-bit overflow.
Integer means widen totals to `i128`. Floating calculations keep rounding
residuals and reject nonfinite inputs or totals. `WindowError::Overflow`
and `NonFinite` include the output name and zero-based row across updates.
An update error invalidates the state. Later calls return `Failed`.
History grows with observed groups, offsets and window widths. No full
window allocation is required for a new group.

## Time-based windows

[Time windows](docs/time-windows.md) accept `keys: &[&str]`, `time: &str`,
`width: i64` and `aggs: &[Agg]`. Pass `&[]` for a single partition.
Widths must be positive and use the timestamp column's unit.

| Operation | Result |
| --- | --- |
| `TimeWindow::new(keys, time, width, aggs)?` | Stateful trailing window. `update(batch)?` consumes a batch and appends one column per alias. |
| `.closed(Closed::Right)` | Default `(t-w, t]`. `Left` includes only the lower boundary, `Both` includes both, `Neither` excludes both. |
| `Resample::new(keys, time, width, aggs)?` | Accumulate `update(&batch)?` calls. `finish()?` consumes the state and returns keys, bin start and aggregates. |
| `.offset(ticks)` | Shift left-closed, right-open bins from the Unix epoch. Default zero. |
| `scan.time_window(keys, time, width, aggs)` | Append a window to a reusable scan. `time_window_closed` takes a final `Closed`. |
| `scan.resample(keys, time, width, aggs)?` | Create a terminal `GroupedScan`. `resample_offset(keys, time, width, offset, aggs)?` changes the origin. |

Use [report reductions](#grouped-reports) for size, valid count, sum,
mean, minimum and maximum. Size and count return zero on an empty
frame. The other reductions return null when there are no valid values.
Output aliases for trailing windows must be new names. Input order
breaks ties. Only rows seen so far can contribute. Resampling omits
empty bins and emits occupied bins in first appearance order, preserving
the timestamp unit and zone.

`TimeWindowError` reports invalid widths, null or decreasing timestamps
within a key, an unrepresentable bin start, changes to the configuration
after binding and underlying `ReportError` values. Row indices are
zero-based across updates. Discard a state after an update error.
Pass a typed empty batch to bind an empty resampling result.

## Dates and timestamps

`Column::Date32(values)` counts days since 1970-01-01.
`Column::Timestamp(unit, zone, values)` counts ticks since midnight on that
day. Ticks with `TimeZone::Naive` follow a local clock. Ticks with
`TimeZone::Utc` or `TimeZone::Named(zone)` are UTC instants. A
[`ZoneName`](#names-of-zones) only says where to show them.
`batch.timestamp(name)` returns the `TimeUnit`, `TimeZone` and a borrowed
slice of nullable ticks. The units are `Second`, `Millisecond`, `Microsecond`
and `Nanosecond`. Both unit and zone participate in schema matching.

The following functions are in `dataframe::temporal`.

| Function | Result |
| --- | --- |
| `parse_date(text)` | Parse Gregorian `YYYY-MM-DD`, years 0000 to 9999, to `i32`. |
| `parse_timestamp(text, unit, zone)` | Parse `YYYY-MM-DDThh:mm:ss` with optional decimal seconds to `i64`. |
| `parse_dates(cells)` | Parse a borrowed text column into `Column::Date32`. |
| `parse_timestamps(cells, unit, zone)` | Parse a borrowed text column into `Column::Timestamp` in the requested unit and zone. |
| `convert_zone(column, target, resolve)` | Convert a borrowed timestamp column to the other clock using a resolver. |
| `with_zone(column, zone)` | The same instants under another zone's name, or under `Utc`. `None` for other columns and for local readings. |
| `local_buckets(column, period, resolve)` | Return local calendar keys for UTC timestamps, preserving nulls. |
| `local_window_clock(column, step, resolve)` | Temporary [rolling calendar clock](#local-window-clock) for a grouped `TimeWindow`. |
| `date_parts(days)`, `timestamp_parts(ticks, unit)` | Year, month and day. The year is `i32` for dates and `i64` for timestamps. |
| `date_bucket(days, period)`, `timestamp_bucket(ticks, unit, period)` | First epoch day as `i64` for `CalendarUnit::Day`, `Week` (Monday), `Month`, `Quarter` or `Year`. |

`TimeZone::Utc` and `TimeZone::Named` require `Z` or a signed `HH:MM` offset and normalizes to UTC.
`TimeZone::Naive` forbids a suffix. Use uppercase `T` and `Z`. Leap seconds
are rejected. Excess fractional digits must be zero. The scalar parsers return
`Result` with `TemporalError` variants `InvalidDate`, `InvalidTime`, `InvalidOffset`,
`ZoneMismatch`, `PrecisionLoss` and `Overflow`. See [calendar examples and format support](docs/dates.md).

### Names of zones

`ZoneName::new(text)` returns `Option<ZoneName>`. A name has 1 to 40
visible ASCII characters, such as `Europe/Berlin` or `+05:30`. `UTC` gives
`None` because `TimeZone::Utc` stands for it. DataFrame doesn't check
that a zone exists and holds no transition rules.

| Method | Result |
| --- | --- |
| `as_str()`, `as_bytes()` | The name. |
| `same(&other)` | Whether both have the same characters. Capitals matter. |

Columns with different names have different types, like columns with
different units. `temporal::with_zone(&column, zone)` changes the name and
leaves every tick alone. It returns `None` between a local reading and an
instant, because that takes a [choice](#convert-a-timestamp-column).

Arrow stores the name. Parquet stores that ticks are in UTC, and the writer
adds an `ARROW:schema` note with the name, as PyArrow does. A file
without a named zone gets no note. JSON Lines output is in UTC with `Z`.

### Convert a text column

Pass the `&[Option<String>]` from `batch.utf8("raw")?` to
`temporal::parse_dates` or `temporal::parse_timestamps`. Both return
`Result<Column, TemporalColumnError>`. Existing nulls keep their positions.
Every present string, including an empty string, must parse. An empty
slice yields an empty column of the requested type.

On the first failure, `TemporalColumnError` gives the zero-based `row`,
the requested `target` as a `DataType` and the parser's `error` as a
`TemporalError`. The input stays available on success and failure.
[The column conversion test](tests/parse_columns.rt) uses `with_column`
to add the parsed dates alongside the raw text.

### Convert a timestamp column

`temporal::convert_zone(&column, target, resolve)` returns
`Result<Column, temporal::ZoneError<E>>`. Target `TimeZone::Naive`
displays instants on a local clock. Targets `TimeZone::Utc` and
`TimeZone::Named(zone)` resolve local readings to instants. The input stays available. Its unit and
null positions carry over to the new column.

The resolver takes `(TimeUnit, i64)` and returns `Result<i64, E>` in
the same unit. It runs on present values in row order and supplies
the zone and transition policy. A non-timestamp gives
`ZoneError::ExpectedTimestamp`. Two local clocks, or two kinds of
instant, give `ZoneError::AlreadyInZone`. Use `with_zone` to rename
the zone of instants. On the first resolver failure,
`ZoneError::ResolveFailed { row, error }` carries the zero-based input row and
the original error. See [converting named zones](docs/dates.md#convert-a-named-zone).

### Local calendar keys

`temporal::local_buckets(&column, period, resolve)` returns
`Result<Column, temporal::ZoneError<E>>`. For each present
instant the resolver supplies local ticks in the same unit.
The resulting `Int64` column gives the signed epoch day of the start
of the containing `CalendarUnit` period. Each period includes its
start and excludes the start of the next period. Null timestamps
keep their positions and yield null keys.

A naive timestamp returns `AlreadyInZone` because it is already a
local reading. Other input types return `ExpectedTimestamp`. Resolver
errors report the first failed row in this batch. To combine files,
use the same zone rules and period for every batch, then pass the
keys to one [grouped report](docs/dates.md#group-utc-events-by-local-day).

### Local window clock

`temporal::local_window_clock(&column, step, resolve)` returns
`Result<Column, temporal::ZoneError<E>>`. Supply `CalendarStep::Day` or
`CalendarStep::Month` from `dataframe::temporal`. It takes the same UTC or
named inputs and resolver as `local_buckets`, with the same null positions,
type checks and first resolver error in the current batch. Each resolved
reading maps to a signed count of days since 1970-01-01 or months since
January 1970.

The result is a temporary `Timestamp(Second, Naive, ...)` column for
[`TimeWindow`](docs/time-windows.md#roll-by-local-day-or-month). Each tick
represents one calendar period. Keep the original timestamps for output,
file storage and elapsed-time calculations. Use the same step and zone rules
across every batch. The temporary column does not record either choice.

### Calendar grid

`temporal::calendar_grid(first: i32, stop: i32, unit: CalendarUnit, limit: usize)`
returns `(Vec<Option<i64>>, i64)`. The first value goes directly into
`Column::Int64`. It holds up to `limit` present keys in chronological order,
one per period intersecting the local epoch days `[first, stop)`. The
first key can precede `first`. Each key uses the same period start as
`date_bucket` and `local_buckets`. No timestamp or time zone is required.

The second value is the first day after the last returned period. It may
exceed `i32::MAX`. If it is less than `stop`, cast it to `i32` and use it
as `first` for the next page. An empty or reversed interval or a zero
limit returns no keys and leaves the cursor at `first`. Use a positive
limit when paging. See [resampling with empty periods](docs/dates.md#resample-with-empty-periods).

## Joining a file query

For a [right or full join across files](docs/file-joins.md#reconcile-deliveries),
`OuterJoin::new(schema, right, pairs, options)` returns `Result<OuterJoin, JoinError>`.
Pass each scan result to `join.push(batch)`, then call `join.finish()` once
on success. Both return `Result<RecordBatch, JoinError>` and share the
same output cap. Drop the state on cancellation.

[File joins](docs/file-joins.md) accept a resident right `RecordBatch`.
All methods consume the plan. Each execution shares immutable lookup
data and starts with fresh cursors and output budgets.

| Call | Result |
| --- | --- |
| `scan.join_on(right, names, kind)` | `Result<Scan, JoinError>` for equal key names |
| `scan.join_with(right, pairs, options)` | `Result<Scan, JoinError>` for explicit left and right names |
| `scan.join_index(index)` | `Scan` using an existing `JoinIndex` |
| `scan.asof_join_by(right, keys, time, strategy, tolerance)` | `Result<Scan, GroupAsOfError>` with [per-key ordering](#grouped-as-of-joins) |

`JoinIndex::new(right, pairs, options)` accepts `Inner`, `Left`,
`Semi` and `Anti`. Other kinds return `JoinError::UnsupportedKind`.
`keys()` lists left keys. `output_names(&left)` validates the layout.
`max_output_rows()` returns the configured ceiling. `probe(left, remaining)`
consumes one batch, using the smaller of the ceiling and the supplied
remaining row count. Subtract each successful result length before
probing again. `probe_limit(left, remaining, Some(n))` requests at most
the first `n` rows, including partial duplicate runs.

A scan enforces the ceiling across all batches of that join. Only an
immediately following `limit` can stop expansion inside a batch. Errors
in the left schema or data appear during execution as `ScanError::Join`
or `ScanError::AsOf`. Project before a join to narrow a Parquet read.
An earlier join preserves all left names for collision checks.

## Lazy file queries

Build a reusable [query](docs/scans.md) with `Scan::new()`. Each method
consumes the plan and returns the next one. `filter(expr)` keeps true
rows, `with_expr(name, expr)` appends or replaces a column, `select(names)`
projects in order and `limit(n)` counts rows at that point across batches.
Cloning a plan lets you create independent branches.

[`with_expr_filtered(name, expr, predicate)`](docs/scans.md#reuse-a-difference)
projects a column and then filters. A matching subtraction at the start of
the predicate can read the projected column. The projection still runs
on the entire batch before the filter starts.

[`scan.explain_named(&schema, "margin")`](docs/scans.md#inspect-a-saved-column)
returns a `NamedPlan` without opening a reader. `Scan` and `GroupedScan`
report saved reads, remaining subtraction rewrites and a possible Int64
source condition. A grouped plan also identifies aggregate outputs that
use the projection. The schema check covers the source condition only.
No SQL is issued.

| Input | Visit or collect | Reader |
| --- | --- | --- |
| Parquet | `visit_parquet`, `collect_parquet` | `Read + Seek` |
| Arrow IPC file | `visit_arrow_file`, `collect_arrow_file` | `Read + Seek` |
| Arrow IPC stream | `visit_arrow_stream`, `collect_arrow_stream` | `Read` |
| JSON Lines | `visit_jsonl`, `collect_jsonl` | `Read`, then schema and batch size as in `jsonl::visit_batches` |
| CSV | `visit_csv`, `collect_csv` | `Read`, then schema and batch size as in `csv::visit_batches` |
| [CSV with missing markers](#missing-markers-in-csv-scans) | `visit_csv_with_markers`, `collect_csv_with_markers` | `Read`, then schema, positional markers and batch size |

Pass a mutable reader first. A visit takes a final `FnMut(RecordBatch) -> bool`
and returns the number of nonempty batches delivered, including the one
that returned `false`. Collect returns a `Vec<RecordBatch>`. Empty inputs
with a schema and zero limits still validate referenced columns.
`ScanError` wraps `Expr`, `Batch`, `Parquet`, `Arrow`, `Csv`, `JsonLines`,
`Window`, `TimeWindow`, `Join`, `AsOf`, `Schema` and `Report` errors. Multi-file queries can also return `File` and `Open`. `window(keys, windows)` adds [grouped
windows](#grouped-windows) at the current point. Each execution has
independent history. A filter after a window still sees the effects of
earlier rows on that window.

`explain_parquet(&mut reader)` returns a printable `ScanPlan` with
`read_columns`, `output_columns`, zero-based `candidate_groups`, `limits`
and an optional inclusive `range`. Parquet can project columns, prune
groups for leading `eq`, `gt`, `ge`, `lt` and `le` comparisons on one
integer column and stop at group boundaries. A pair of these
comparisons on the same column can use `and` or `or`. The [scan guide](docs/scans.md#inspect-a-parquet-query)
covers residual filtering and which errors skipped groups can hide.
Arrow, CSV and JSON Lines apply the
operations after decoding each batch.

`group_by(keys, aggs)` returns `Result<GroupedScan, ReportError>`.
The grouped plan exposes the same collect methods. Each consumes the
plan and yields a single [report](#grouped-reports), even when no rows
match. Its Parquet explanation shows the input to the aggregation.
Collection automatically requests the key and measure inputs.

## Multi-file scans

[Align files by name](docs/files.md) against the same logical `Schema`.

| Method | Behavior |
| --- | --- |
| `Schema::new(&[(&str, DataType)])?` | Declare a nonempty, ordered set of distinct nonempty names. |
| `Schema::union(&[&RecordBatch])?`, `Schema::union_schemas(&[&Schema])?` | Union compatible fields in first-seen order. Reapply any cast permissions after a union. |
| `schema.fields()`, `schema.empty_batch()` | Borrow names and types or build a typed zero-row batch. |
| `schema.project(names)?` | Return a reordered subset with any existing cast permissions. |
| `schema.allow_numeric_cast(name)?` | Consume and return the schema with checked conversion to that field's target type enabled. Floating conversions may round, and conversion to integers truncates toward zero. |
| `schema.validate(&batch)?` | Check the names and types of the supplied fields. Extra columns fail. Missing columns are allowed. |
| `schema.align(batch)?` | Check values during permitted casts, move matching buffers and fill missing fields with typed nulls. |

Schema operations use `SchemaError`. A failed cast identifies the
column and the underlying expression error. Date and timestamp types
require an exact match. Categorical codes remain local to each batch.

`scan.visit_files(&schema, inputs, visit)?` returns the number of batches
delivered. `scan.collect_files(&schema, inputs)?` returns a vector of
batches. `GroupedScan::collect_files` consumes the plan and returns one
batch. Inputs implement `IntoIterator<Item = Input<'a>>`.

- `Input::batch(batch)` takes ownership of a `RecordBatch`.
- `Input::parquet(&mut reader)` and `Input::arrow_file(&mut reader)` require `Read + Seek`.
- `Input::arrow_stream(&mut reader)`, `Input::csv(&mut reader, fields, rows)` and `Input::jsonl(&mut reader, fields, rows)` require `Read`. Text readers use the source fields and batch size.
- `parquet_path`, `arrow_file_path`, `arrow_stream_path`, `csv_path` and `jsonl_path` take `&Path` in place of the reader. Each opens only when reached.

A shared executor binds selectors to the target schema once and carries
limits, windows and reductions in iterator order. A zero limit still
checks the logical plan. `ScanError::File { index, error }` identifies
the zero-based source of an open, read, alignment or intermediate scan
error. `Open` retains the path and I/O error kind. Plan errors and terminal
report errors use the enclosing scan's error variants directly.

## Bounded reads

All visitors take `&mut reader` first and a `FnMut` callback last. Returning
`false` stops delivery. Success returns the number of batches delivered,
including the last one. Errors leave completed callbacks in effect.
[Reading in batches](docs/reading.md) shows each input style.

| Function | Input | Callback argument |
| --- | --- | --- |
| `csv::visit_with(reader, batch_rows, convert, visit)` | `Read` | `DataFrame<T>` |
| `csv::visit_batches(reader, schema, batch_rows, visit)` | `Read` | `RecordBatch` |
| `jsonl::visit_batches(reader, schema, batch_rows, visit)` | `Read` | `RecordBatch` |
| `arrow::visit_stream(reader, visit)` | `Read` | `RecordBatch` |
| `arrow::visit_file(reader, visit)` | `Read + Seek` | `RecordBatch` |
| `parquet::visit_file(reader, visit)` | `Read + Seek` | `RecordBatch` |
| `parquet::visit_columns(reader, names, visit)` | `Read + Seek` | Projected row group |
| `parquet::visit_columns_i32_range(reader, names, column, low, high, visit)` or `visit_columns_i64_range` | `Read + Seek` | Projected candidate group using inclusive integer bounds |
| `parquet::visit_filtered_i64(reader, key, low, high, payload, visit)` | `Read + Seek` | Matching `Vec<(i64, Option<i64>)>` pairs from one nonempty result group |

- **JSON Lines** accepts up to 1 MiB per line with 8 KiB of read-ahead. See [JSON Lines](#json-lines).
- **CSV** with `visit_with` uses the same converter as `parse_with`. The 8 KiB buffer can read ahead. `MAX_RECORD_BYTES` is 1 MiB per encoded record including the header, excluding its final line terminator. `VisitError<E>` distinguishes `ZeroBatchSize`, `Io`, `InvalidUtf8`, `RecordTooLarge`, `Csv` and `Conversion`. Record numbers start at 1 for the header. Errors discard a partial block.
- **Arrow** allows 16 MiB per message metadata section or file footer and 256 MiB per message body. Each batch has a fresh 16,777,216-cell budget, 256 MiB for decoded compressed buffers and 64 MiB for expanded dictionary text and binary values. Retained dictionaries share a separate 16,777,216-cell and 256 MiB budget. Streams accept an end marker or EOF between messages.
- **Parquet** checks all chunk ranges and metadata before delivery. The footer limit is 64 MiB. A compressed chunk may occupy up to 512 MiB. Cell, uncompressed data and expanded text limits below apply per group. File-wide column and chunk limits still apply.

Arrow and Parquet visitors return their format's `Error`, including `Io`.
Limits bound specific inputs or decoded data. Process memory also includes
the runtime, allocations, metadata and any data the caller retains.

## Arrow IPC

### Reading a list column

For text and floating-point elements, see [typed IPC lists](docs/arrow_list_types.md).

Call `arrow::read_list_i64_stream(bytes, "items", "item")` for a stream
or `arrow::read_list_i64_file(bytes, "items", "item")` for a file.
Pass the complete little-endian V5 input in memory. Both readers expect
exactly one uncompressed record batch and an end marker.
The two names declare the parent and child fields.
Both must be nullable. The parent must be a List with signed 32-bit
offsets, the child signed Int64. The reader rejects custom metadata,
schema features, dictionaries, other shapes, trailing bytes and extra
batches. It consumes the existing IPC cell budget, charging two cells
per parent and one per child, at least one row per node.

The result is a `NestedColumn`. Check `column.levels()[0].range(row)`
before reading children from `column.flat_values()`. A null list can
mask a nonempty span. An empty list has a present range of length zero.
`arrow::ListIpcError` distinguishes framing, schema, parent buffers,
item buffers and invalid list boundaries. The [PyArrow stream test](tests/list_ipc.rt)
shows how to read the output. The flat APIs below still accept only
flat schemas.

Use `arrow::write_list_i64_stream(&lists, "items", "item", max_bytes)`
or `arrow::write_list_i64_file` with the same arguments. Both write one
uncompressed V5 batch and preserve the original offsets and children,
including those hidden by a missing parent. The file adds the Arrow
signature and a footer indexing the batch.

The [file reader](tests/list_ipc_file.rt) checks the declared names
against a combined 1 MiB UTF-8 limit, then checks the file signatures
and footer. The footer and opening message must each match the declared
schema. A file must have no dictionary blocks and exactly one batch
entry. Its offset, metadata length and body length must match the batch
found after the opening schema. The end marker must finish immediately
before the footer. A bad index gives a framing error before the reader
allocates the list column.

The writers first check that the two field names together occupy at most
1 MiB in UTF-8. They require one list layer over an Int64 column or
return `arrow::Error::UnsupportedType`. They charge the reader's cell budget
before constructing the buffers and check each offset fits signed 32 bits.
The last check compares the complete encoded size with `max_bytes`,
including padding and framing. Equality passes. Peak memory can exceed this limit. All size failures return
`arrow::Error::LimitExceeded`. See the [round trips](tests/list_ipc_write.rt)
and [PyArrow checks](tests/list_ipc_write_reference.py).

### Flat batches

Use [Apache Arrow IPC](https://arrow.apache.org/docs/format/Columnar.html) files for stored data and IPC streams for sequential message framing. The slice APIs take complete inputs in memory. For a reader, use [bounded reads](#bounded-reads). Slice reads allocate typed columns and return `Result<Vec<RecordBatch>, arrow::Error>`. Writers return `Result<Vec<u8>, arrow::Error>`.

```rust
use dataframe::{arrow, Column, RecordBatch};

let batch = RecordBatch::new(vec![
    ("temperature".to_string(), Column::Float64(vec![Some(12.5), None])),
]).unwrap();
let bytes = arrow::write_file(&[batch]).unwrap();
let records = arrow::read_file(&bytes).unwrap();
let stream = arrow::write_stream_with_compression(&records, arrow::Compression::Lz4).unwrap();
assert_eq!(arrow::read_stream(&stream).unwrap(), records);
```

The writer needs at least one batch, which may have zero rows. All batches must agree on names, order and types. Fields are written as nullable. A schema with no batches decodes to an empty vector.

Supported IPC messages use V5 metadata, little-endian buffers, the continuation marker and the nine flat [column types](#typed-columns) on disk. Categorical inputs are written as `Utf8`. The library checks field types, validity counts, UTF-8, buffer offsets and file block metadata. Nested arrays and custom schema metadata are unsupported.

`write_file` and `write_stream` default to uncompressed buffers. Pass `arrow::Compression::Lz4` or `arrow::Compression::Zstd` to `write_file_with_compression` or `write_stream_with_compression`. The writer stores a buffer uncompressed when the frame would be larger. Readers detect compression per batch. Decoded buffers in compressed batches share a 256 MiB limit.

Dictionary arrays decode to ordinary nullable columns. Indices may be signed or unsigned integers of 8, 16, 32 or 64 bits. Null indices and null dictionary values both produce nulls. Files and streams support dictionary deltas. Streams also support replacement dictionaries. The writer emits plain arrays.

The following cumulative limits apply to slice reads and writes. A schema may contain up to 65,536 columns and 1 MiB of field names. A message sequence may contain up to 16,777,216 cells and 64 MiB of field names summed across batches. A zero-row batch counts as one row for this limit. Dictionary values count toward the cell limit, and expanded dictionary strings and binary values have a separate 64 MiB budget.

### Compact nullable columns

[Compact batches](docs/compact.md) store `Int32`, `Int64`, `Float32`,
`Float64`, `Date32`, `Timestamp` and `Boolean`. They keep numeric values
in little-endian order and use least significant bit first for validity
and Boolean data. Null payloads and unused high bits are ignored.

| Call | Result or constraint |
| --- | --- |
| `CompactColumn::from_buffers(ty, len, validity, values)` | Validate owned vectors. Empty validity means all present. Otherwise bitmap lengths must equal `ceil(len / 8)`. |
| `CompactColumn::pack(&column)`, `to_column()` | Convert to or from expanded storage. `unpack_into(&mut column)` reuses a same-type destination. |
| `get(row)`, `int64(row)`, `float64(row)` | Return `Result<Option<Value>, CompactError>` or the typed equivalent. Out-of-range indices and wrong types are errors. |
| `data_type()`, `null_count()`, `validity()`, `values()` | Inspect metadata and byte slices. `into_buffers()` returns the two owned vectors in validity, values order. |
| `sum_i64()`, `filter(&mask)` | Checked integer sum with `SumOverflow(row)` or `None` for no values. A Boolean mask retains only true rows. |
| `CompactBatch::new(columns)` | Accept named packed columns with the same length and nonempty, unique names. At least one column is required. |
| `CompactBatch::pack(&batch)`, `to_batch()` | Convert all columns. Access them with `column(name)`, `columns()` or `into_columns()`. |
| `eval(&expr)`, `filter_expr(&expr)`, `with_expr(name, &expr)` | Checked fixed-width expressions returning a column or batch. `with_expr` consumes the input batch. Text literals, `and` and `or` can cause temporary expansion. |

Both types provide `len()`, `is_empty()` and `buffer_bytes()`. The byte
count excludes unused capacity and metadata. Constructors and numeric
accessors return `CompactError` on failure. Expressions use `ExprError`.

`arrow::read_compact_file` and `arrow::read_compact_stream` take the
same readers as the corresponding visitors. They return all batches.
Both accept plain, LZ4 or Zstandard IPC without dictionaries.
`arrow::read_compact_file_reusing(&mut reader, previous)` and
`arrow::read_compact_stream_reusing(&mut reader, previous)` consume
a previous `Vec<CompactBatch>` to recycle storage while validating
the new input.
`parquet::read_compact(&mut reader)` and
`parquet::read_compact_columns(&mut reader, names)` return one batch
per row group. Project only supported types in mixed files.

### Compact Arrow integer streams

`arrow::read_integer_stream(&mut reader)?` collects a signed `Int32` or
`Int64` IPC stream in an owned `arrow::IntegerTable`. It retains the
value buffers and null maps after the reader closes. Plain, LZ4 and Zstandard
batches can mix. Dictionary arrays and other types are rejected.
The cumulative IPC limits above apply.

```rust
use dataframe::{arrow, Column, RecordBatch};
let batch = RecordBatch::new(vec![
    ("n".into(), Column::Int32(vec![Some(5), None, Some(-2)])),
]).unwrap();
let bytes = arrow::write_stream(&[batch]).unwrap();
let table = arrow::read_integer_stream(&mut bytes.as_slice()).unwrap();
assert_eq!(table.get("n", 1).unwrap(), None);
assert_eq!(table.null_count("n").unwrap(), 1);
assert_eq!(table.sum("n").unwrap(), Some(3));
```

`fields()` returns names and types in input order. `len()` and `is_empty()`
describe the complete table. `buffer_capacity()` reports retained buffer capacity in bytes, excluding metadata. `get(name, row)` widens a single present
value to `i64`. Out-of-range rows and unknown columns return `BatchError`.
`sum(name)` returns `None` for an empty or all-null column. The first
overflow identifies the column and the global zero-based row.
Use `read_stream` for full `RecordBatch` operations on mixed types.

## Zstandard frames

`dataframe::zstd::encode(&bytes)` returns a `Vec<u8>` containing a
[Zstandard frame](https://www.rfc-editor.org/rfc/rfc8878.html). The
encoder chooses raw, run-length or compressed blocks with a maximum
size of 128 KiB. It uses predefined sequence tables and requires no
external dictionary.

`zstd::decode(&frame, expected)` returns `Option<Vec<u8>>`. Supply the
exact total decoded byte count. A stream must contain at least one
data frame. The reader supports concatenation, skippable frames and
optional content checksums. It rejects a nonzero dictionary ID, a
window or total output over 512 MiB, truncation and size mismatches.
IPC and Parquet apply their own limits before decoding. See the
[compression example](docs/columnar.md#zstandard-compression).

## Parquet

For one nested column, use [`parquet::write_i64_lists(field, rows, max_pairs)`](docs/columnar.md#write-nullable-integer-lists).
It returns a complete Parquet file with one optional LIST of optional
INT64 values. [`parquet::read_i64_lists(bytes, field, max_pairs)`](docs/columnar.md#project-a-nullable-list-from-parquet)
projects a `NestedColumn` from one group with one or two such fields.
The selected column can span up to 16,384 row-aligned, uncompressed PLAIN DataPageV2 pages.
The batch readers and writers below use flat schemas.

[Apache Parquet](https://parquet.apache.org/docs/file-format/) files use one row group per `RecordBatch`. Supply at least one batch. The names, column order and types must agree. The writer emits flat, nullable columns and records minimum and maximum values for Int32 and Int64 columns with at least one non-null value.

```rust
use dataframe::{parquet, Column, RecordBatch};

let batch = RecordBatch::new(vec![
    ("id".to_string(), Column::Int64(vec![Some(10), None, Some(25)])),
]).unwrap();
let options = parquet::WriteOptions {
    version: parquet::DataPageVersion::V2,
    compression: parquet::Compression::Snappy,
    checksum: true,
};
let bytes = parquet::write_file_with_options(&[batch], options).unwrap();
let groups = parquet::read_file(&bytes).unwrap();
assert_eq!(groups[0].len(), 3);
assert!(parquet::read_i64_range(&bytes, "id", 30, 50).unwrap().is_empty());
assert_eq!(parquet::read_i64_range(&bytes, "id", 10, 10).unwrap(), groups);
```

`read_i32_range(bytes, name, low, high)` and `read_i64_range(bytes, name, low, high)` use row group statistics to skip groups that cannot match the inclusive bounds. Choose the function matching the column width. **Both return complete candidate groups**. Apply a row predicate to remove nonmatching rows. Missing bounds keep a group. Both functions trust the producer's statistics.

`read_columns(bytes, names)` decodes a nonempty subset of columns in the
requested order. Duplicate, missing or empty selections return
`parquet::Error::InvalidSchema`. Combine projection and pruning with
`read_columns_i32_range(bytes, names, column, low, high)` or
`read_columns_i64_range`. The range column may be absent from the output.
Both return complete candidate groups with just the selected columns.
The reader validates the whole schema, chunk metadata and size limits.
It skips decoding and checksum checks for pages it does not need.
For these slice functions the input is a complete file in memory. Use [bounded reads](#bounded-reads) to fetch only the selected chunks.

[Visit matching pairs](docs/reading.md#read-integer-pairs-by-key)
with `visit_filtered_i64`. Give two distinct `Int64` columns and an inclusive
key range. Missing keys never match. Missing payload values remain null.
Reversed bounds give `InvalidMetadata`, missing or repeated names give
`InvalidSchema`, and the wrong type gives `UnsupportedType`. The reader
checks every key in each visited group. It can skip the unread part of a
required, uncompressed PLAIN V1 payload page when no key in that span
matches. **Skipped bodies receive no checksum check.** Use a stable source.

Use `write_file(&batches)` for uncompressed V1 pages without checksums. `write_file_with_compression` changes the codec. With `write_file_with_options`, choose the data page version and set `checksum: true` to add CRC32 checksums to data and dictionary pages.

- **Types** include the nine flat [column types](#typed-columns), required or optional. Categorical inputs are written as `Utf8`. Timestamps support milliseconds, microseconds and nanoseconds. Second precision returns `UnsupportedType`. Nested fields are unsupported.
- **Encodings** include PLAIN, dictionary indices and RLE booleans. Repeated Int32, Float32, Date32, Timestamp, Binary and Utf8 values use a dictionary when the chunk contains at most 256 distinct values and the estimated savings cover the header.
- **Compression** is detected per column chunk. The codecs are `Uncompressed`, `Snappy`, `Gzip`, `Zstd` and `Lz4Raw` (Parquet LZ4_RAW). V2 pages leave definition levels uncompressed and may store values uncompressed when compression would increase their size.
- **Integrity** checks cover every fully decoded page that carries a CRC32, including dictionary pages. A checksum mismatch returns `parquet::Error::InvalidPage`. Skipped row groups are not checked.

Files are limited to 4,096 columns and 16,384 column chunks. Slice reads and writes allow 8,388,608 cells. The slice reader caps the total uncompressed column chunks at 512 MiB. Text, binary values and repeated field names share a 256 MiB budget.

## JSON Lines

The [JSON Lines guide](docs/jsonl.md) includes a streaming file example.
`jsonl::visit_batches(&mut reader, &schema, batch_rows, visit)` returns
`Result<usize, jsonl::Error>`. A schema is a nonempty ordered slice of
`(&str, jsonl::JsonType)` with unique nonempty names. The batch size must
be positive. Return `false` to stop after the current batch. An empty
stream yields zero batches.

| `JsonType` | Accepted JSON input |
| --- | --- |
| `Int32`, `Int64` | Integer tokens within the declared range |
| `Float32`, `Float64` | Numbers that convert to finite values |
| `Boolean`, `Utf8` | Boolean literals or JSON strings, respectively |
| `Date32`, `Timestamp(unit, zone)` | ISO strings using the [temporal parsers](#dates-and-timestamps) |

Each UTF-8 line must contain one flat object. Absent fields and explicit
nulls produce null cells. The parser rejects blank lines, a byte order
mark, nested values, duplicate keys after decoding escapes and unknown
fields. It accepts LF, CRLF and a final object without a newline.
`MAX_LINE_BYTES` is 1 MiB excluding the line ending. Reads can buffer up
to 8 KiB ahead. A partial batch is discarded on error.

`Syntax` gives a one-based line and byte column. `UnknownField`,
`DuplicateField` and `Conversion` carry the line and name. Other errors
include `ZeroBatchSize`, `Schema`, `InvalidUtf8`, `LineTooLarge`,
`UnsupportedType` and `Io`.

`jsonl::write_batch(&mut writer, &batch)` writes one LF-terminated object
per row in column order, including explicit nulls. Categories use string
labels. Dates and timestamps use years 0000 through 9999. UTC timestamps
end in `Z`. Binary columns, nonfinite floats and oversized lines are
rejected. Writer line numbers start at one per call. A conversion error
leaves earlier lines written. An I/O failure can also leave a partial line.

## CSV

All CSV entry points skip one leading UTF-8 byte order mark, even when
it spans reads. A mark inside a quoted header or a later field is data.
`to_csv()` quotes a first header beginning with U+FEFF to preserve it.

### Typed CSV batches

`csv::visit_batches(&mut reader, &schema, batch_rows, visit)` returns
`Result<usize, csv::BatchReadError>`. The schema is an ordered slice of
`(&str, csv::CsvType)` matching the header exactly. Choose `Int32`,
`Int64`, `Float32`, `Float64`, `Boolean`, `Utf8`, `Date32` or
`Timestamp(unit, zone)`. Empty text stays empty. Empty cells in other
columns become null. Floats must be finite. Booleans use `true` or `false`.
Dates and timestamps use the [ISO parsers](#dates-and-timestamps).

Return `false` from the callback to stop. The same [record limits](#bounded-reads)
apply. Header name mismatches and cell conversion errors identify one-based
field positions. Width errors report expected and actual field counts.
Duplicate headers report the repeated name. Record 1 is the header.
See the [CSV query example](docs/scans.md#process-results-as-they-arrive).

### Missing markers in CSV scans

Use `Scan::collect_csv_with_markers` or `Scan::visit_csv_with_markers`
to give a non-text column one extra missing value. In this record
the zone stays `"N/A"` and the rider count is null.

```rust
use dataframe::Scan;
use dataframe::csv::CsvType;

let schema = [("zone", CsvType::Utf8), ("riders", CsvType::Int64)];
let markers = [None, Some("N/A")];
let mut input = "zone,riders\nN/A,\"N/A\"\n".as_bytes();
let batches = Scan::new().collect_csv_with_markers(&mut input, &schema, &markers, 1).unwrap();
assert_eq!(batches[0].utf8("zone").unwrap(), &[Some(String::from("N/A"))]);
assert_eq!(batches[0].int64("riders").unwrap(), &[None]);
```

Pass `&[Option<&str>]` between the schema and batch size, in input
schema order. The visitor follows the batch size. `None` and omitted
trailing entries keep the defaults. Extra entries and entries for
`Utf8` columns are ignored. Empty cells still become null in non-text
columns. Matching happens after CSV unquoting and before type conversion,
filtering and projection. Case and whitespace matter.

### Typed rows

Use `dataframe::csv::parse_with` to convert each record as it is read. The callback receives the fields in header order as a slice of strings. It returns a row or an error. Only the converted rows go into the output table.

```rust
let text = "station,mm\n3,7\n1,4\n3,2\n";
let rain = dataframe::csv::parse_with(text, |fields| {
    let [station, mm] = fields else { return Err("expected two columns"); };
    let id = station.parse::<i64>().map_err(|_| "station")?;
    let amount = mm.parse::<i64>().map_err(|_| "mm")?;
    Ok((id, amount))
}).unwrap();

let totals = rain.group_sum_i64(|row| row.0, |row| row.1).unwrap();
assert_eq!(totals.rows(), &[(1, 4), (3, 9)]);
```

The reader checks the header and each record's width before calling the converter. It stops on the first failure. `ReadError::Csv` wraps a syntax error. `ReadError::Conversion { record, error }` includes the callback's error and the record number, counting the header as 1.

### Missing markers in typed rows

Inside `csv::parse_with` or `csv::visit_with`, call a converter only on
fields where a marker means missing. For example,
[`csv::nullable_i64(fields[1], "N/A")`](tests/csv_markers.rt) reads
a rider count. In the record `N/A,"N/A"`, keeping `fields[0]` as a
string preserves the zone label `N/A` and the count becomes `None`.

| Converter | Value in `Ok(Some(value))` | Error type tag |
| --- | --- | --- |
| `csv::nullable_i32(text, marker)` | `i32` | `CsvType::Int32` |
| `csv::nullable_i64(text, marker)` | `i64` | `CsvType::Int64` |
| `csv::nullable_f32(text, marker)` | finite `f32` | `CsvType::Float32` |
| `csv::nullable_f64(text, marker)` | finite `f64` | `CsvType::Float64` |
| `csv::nullable_bool(text, marker)` | `true` or `false` | `CsvType::Boolean` |
| `csv::nullable_date(text, marker)` | `i32` days since 1970-01-01 | `CsvType::Date32` |
| `csv::nullable_timestamp(text, marker, unit, zone)` | `i64` ticks | `CsvType::Timestamp(unit, zone)` |

Both arguments `text` and `marker` are `&str`. An empty field or an
exact match after CSV decoding returns `Ok(None)` before conversion.
Case and whitespace matter. An empty marker selects only empty fields.
Other inputs follow the typed batch conversion rules. A failed conversion
returns `Err` with the tag above. Propagate it with `?` to include the
record number in the reader error, or map the tag to a field name first.
These helpers leave the defaults for `visit_batches` and scans unchanged.

### String tables

`dataframe::csv::parse(text)` reads a header and comma-separated UTF-8 records into a `CsvTable`. Its `columns` are strings and its `rows` are a `DataFrame<Vec<String>>`. Empty fields stay empty strings. Convert values explicitly with `try_select` when you need typed rows.

```rust
let table = dataframe::csv::parse("name,n\na,7\nb,3\n").unwrap();
let n = table.column_index("n").unwrap();
let numbers = table.rows.try_select(|row| row[n].parse::<i64>()).unwrap();
assert_eq!(numbers.rows(), &[7, 3]);
```

- `column_index(name)` returns a zero-based position or `None`.
- `to_csv()` checks the header and row widths, quotes special characters and writes LF record endings.
- Fields can contain quoted commas, escaped double quotes and quoted line breaks. Whitespace is preserved.
- `CsvError` distinguishes `MissingHeader`, `DuplicateColumn`, `InvalidQuote` and `Width`. Error positions count records and fields from one, including the header.

[CSV input and output](examples/summarize.rt) · [CSV tests](tests/csv.rt)

## Proofs

[Learn how to read a contract](docs/verification.md) using a left join as an example.

On main, `./run prove` checks the public [dataframe target](BUILD.bazel), its local
dependencies and the optional [regex crate](dataframe_regex/BUILD.bazel).
The table describes individual guarantees. In particular, filtered visits
and temporary files have the narrower contracts described below.

| Area | What the contracts say |
| --- | --- |
| [Typed rows](dataframe_frame/src/lib.rt) | The exact rows and their order for projections, filters, sorting, `unique_by`, top-k, ranks, counts, partitions, pivots and lazy queries. |
| [Joins of typed rows](dataframe_frame/src/join.rt) | The pairs of each kind of join, the single match of a lookup join, and the as-of match for each strategy and tolerance. |
| [Groups and statistics](dataframe_frame/src/group.rt) | The rows of each group, and the sums, means, extrema, quantiles, variance, covariance and correlation computed from them. `group_sum_i64` gives the same totals and overflows as the generic `group_sum`. |
| [Windows](dataframe_frame/src/window.rt) | Every value of running totals, rolling sums and means, offsets and group transforms. |
| [Named column sorting](src/batch/sort.rt) | One stable permutation of all input positions determines every output column. Missing and unsupported keys give the specified errors. |
| [Linear interpolation](dataframe_frame/specs/Interpolation.antt) | Per-key order checks, preceding and following observations, span checks and binary64 estimates. Batch contracts track global error positions, saved observations and reverse batch order. |
| [Limited grouped fills](dataframe_frame/specs/Fills.antt) | A present value resets its key's allowance. Each filled null consumes one copy. The output and remaining state follow the selected direction across batches. |
| [Typed average and percentile ranks](dataframe_frame/specs/Ranks.antt) | One result per input position, with each competition rank adjusted by half the number of other tied rows. Percentiles divide by the full rank count. |
| [Grouped ranks](specs/GroupRanks.antt) | Competition ranks count smaller rows in the group. Dense ranks count distinct smaller values. Average ranks add half the number of other tied rows to the competition rank. Each rank returns to the corresponding input position. Missing and floating columns give the specified errors. |
| [Zone conversion](specs/TypedCells.antt) | Source and target checks, preserved unit and null positions, resolver results in order and the first failed row. Local keys use the half-open calendar period containing each resolved tick. The resolver supplies transition rules. `with_zone` changes the zone and no tick. |
| [Named pivot](specs/Pivot.antt) | Header order and bounds, grouped keys, duplicate rejection, source cells and nulls for missing coordinates. |
| [Named unpivot](specs/Unpivot.antt) | Checked shape limits, identifier projection, measure labels and values in block order, and the first failure. |
| [Named columns](src/batch.rt) | The columns, types and cells after each edit, and which check fails first. |
| [Expressions and selectors](src/expr.rt) | The value of each row, null rules and the first row that fails. Packed evaluation gives the same result as the plain one. |
| [Named joins](src/named_join.rt) | The matching rows, their order, the output columns and the row limit. This includes joins with a saved index, reindexing with a bounded duplicate check and as-of joins. |
| [In-memory batch reports](specs/Grouping.antt) | Name validation, the rows retained by each filter, the first filter or report error and the final grouped table over all retained rows. |
| [Reports and time windows](src/report.rt) | Each group's results across any number of batches, for grouped reports, grouped windows, time windows and resampling. |
| [Temporal columns](src/temporal.rt) | Preserve nulls and row order, apply the ISO parser to every present value and report the first invalid row, target type and cause. |
| [Calendar grids and window clocks](dataframe_calendar/specs/Lib.antt) | Each grid step advances to the excluded end of its period. A page stops at its row limit or after covering the range. Window ticks identify the resolved local day or the consecutive month number of its Gregorian date. |
| [Text, dates and categories](dataframe_calendar/src/lib.rt) | Case mapping, searching and slicing of text, parsing and printing of dates and timestamps, calendar arithmetic and dictionary codes. |
| [CSV and JSON Lines](src/csv.rt) | The table that a text means, the text that a table gives, and the record and reason of the first error. The streaming readers give the same rows in blocks of the size that you ask for. |
| [Arrow and Parquet](src/parquet.rt) | The bytes that the writers produce, where a compressed part is one that decodes to the right data. The batches that the readers return for the bytes that the source gave, or the error. |
| [Codecs](zstd/src/lib.rt) | The bytes that LZ4, Snappy, gzip and Zstandard input decodes to. What the encoders write decodes to their input. |
| [CSV field converters](src/csv/batches.rt) | Empty fields and exact markers yield null. Any other input yields a value of the requested type or the corresponding type tag if no value satisfies its parsing rules. |
| [Scans](src/scan.rt) | The result of a plan over CSV, JSON Lines, Arrow and Parquet input and over lists of files, including limits, early stops and skipped row groups. |

The library is also proved to stay inside its slices, not to overflow an
integer, not to shift too far and not to lose bits in a cast. The
[lz4](lz4/src/lib.rt), [zstd](zstd/src/lib.rt), [dataframe_codecs](dataframe_codecs/src/lib.rt),
[dataframe_calendar](dataframe_calendar/src/lib.rt), [dataframe_floats](dataframe_floats/src/lib.rt) and
[dataframe_texts](dataframe_texts/src/lib.rt) crates are proved not to panic.

Every function in `dataframe_calendar` is also proved to finish. This covers
date and timestamp parsing, zone names, calendar windows and paged grids.
The [loop measures](dataframe_calendar/proofs/Invariants.antt) count the
bytes left to read or the rows left on the page. A call can still return
an error such as `InvalidDate`. The proof gives no time bound.

The [LZ4 crate](lz4/src/lib.rt) also proves termination for block and
frame encoding, decoding and checksums. Its
[loop measures](lz4/proofs/Invariants.antt) cover rejected inputs too.
File reads and writes are outside this guarantee.

The [Zstandard crate](zstd/src/lib.rt) proves that in-memory frame encoding
and decoding terminate. Its [loop measures](zstd/proofs/Invariants.antt)
also cover malformed input. External dictionaries remain unsupported.

The [Parquet byte codecs](dataframe_codecs/src/lib.rt) also prove
termination for Snappy blocks, gzip members, DEFLATE and checksums.
The [measures](dataframe_codecs/proofs/Invariants.antt) cover in-memory
processing, including inputs that the decoder rejects.

The [typed forward windows](dataframe_frame/src/forward.rt) and
`DataFrame::rows` prove termination and panic freedom. The final
window flush counts how many entries remain to be emitted.

The typed frame also proves termination for these operations.

- [Row operations](dataframe_frame/src/rows.rt) include slicing, concatenation,
  deduplication, optional and fallible projections, and dropping or filling
  missing values.
- [Offsets](dataframe_frame/src/offset.rt) include grouped and ungrouped
  shifts and integer differences, including negative periods. The proof also
  covers `transform_by`.
- [Keyed operations](dataframe_frame/src/lib.rt) include sorting, partitioning,
  `left_join` and `group_sum`. Termination includes returning an error on
  a duplicate right key or a sum overflow.
- The proofs also cover construction, length and emptiness queries,
  `into_rows`, `select`, `filter`, [equality joins](dataframe_frame/src/join.rt)
  and [as-of joins](dataframe_frame/src/asof.rt).

For a concrete call, your callbacks and the methods of the trait bounds
must finish. This includes key comparisons, cloning values and dropping
captured values. The proof does not establish those properties for
arbitrary user code. An equality join can still emit every pair of rows.

[Grouped fills](dataframe_frame/src/fill.rt) and
[linear interpolation](dataframe_frame/src/interpolate.rt) prove
termination, both for whole tables and across batches. For your key and
value types this assumes that their `Ord`, `Clone` and `Drop` methods
finish.

The contracts rest on these limits:

- A callback has to accept every row. What a method returns is stated in terms of what your callback returns, and a panic in a callback reaches the caller. The same goes for your own `Clone`, `Eq` and `Ord`.
- `parquet::visit_filtered_i64` proves the reversed-bounds error and a returned count of at most 16,384 on success. The runtime limits callbacks, but the proof does not track calls or establish which rows they receive.
- [Grouped CSV sums](docs/spilling-groups.md) and [budgeted joins](docs/budget-join.md) need an unused path in a private directory. The contracts of `Scan::sum_csv_spilling` and `RecordBatch::join_with_budget` do not establish the values read back from the temporary file. These two operations and the filtered Parquet visitor can panic.
- A reader's results are stated for the bytes that the source gave. The proofs don't cover the operating system, the disk or a source behind `dyn`.
- `CompactBatch::to_batch`, `Categorical::encode` and `JoinView::into_batch` can panic in principle. The first and last one re-check a table that is already valid, and `encode` stops at more than 2^32 labels.
- `IntegerTable::buffer_capacity` is only proved to be at least the size of the data, because the allocator picks the rest.
- The `Debug` text of internal state has no contract.
- The contracts follow our [specifications](src/) of the file formats. That other programs read them the same way is [tested with PyArrow](tests/interop/).

The [tests](tests/) and examples compile with `--unproved`.
