# Changelog

[Installation](docs/getting-started.md) · [Compatibility policy](docs/compatibility.md) · [Development history](docs/history.md)

## Unreleased

- Include `dataframe_regex` in `./run prove` and check the target list in
  `./run check`. Document the limits of spill and filtered Parquet proofs.

- [Select Series rows](API.md#select-series-rows) by label or signed position. Repeated keys retain all matching rows in their original order.

## 0.5.0

- [Labeled series](API.md#labeled-series) pair values with ordered labels.
  Broadcast a nullable scalar, read a singleton with `item()` or move both
  columns into an indexed batch.

- [`RangeIndex`](API.md#arithmetic-row-labels) stores integer labels as a
  start, exclusive stop and signed step. Look up labels and positions or
  slice in either direction without allocating a label array.

- [Build integer intervals](API.md#intervals) with open or closed ends.
  Check whether a point falls inside, compare overlapping intervals or
  construct a nullable array from breaks, tuples or paired bounds.
  [Look up every matching position](API.md#look-up-interval-labels),
  including duplicate labels, and [cut nullable integers into bins](API.md#cut-values-into-bins)
  with explicit edges.

- [Align two batches](API.md#align-two-batches-on-both-axes) to the left
  labels, the right labels or the labels shared by both. Each method
  selects rows and payload columns together. All four alignment modes
  now offer a `_with_nulls` variant that can match missing labels,
  including null components of multi-column keys. Outer alignment with
  matching enabled sorts nulls last on differing axes.

- [Sample rows with replacement](API.md#weighted-sampling-with-replacement)
  using integer weights and caller-supplied tickets. Reuse the cumulative
  weights across samples without cloning rows. The contracts guarantee
  success for valid inputs and identify the first overflowing weight or
  out-of-range ticket.

- Choose [missing markers by CSV column](API.md#missing-markers-in-csv-scans)
  with `Scan::visit_csv_with_markers` and `Scan::collect_csv_with_markers`.
  Existing scans keep their defaults. Proofs that unpack `batches_read`
  should use `MarkedBatchVisits` with `(schema, [])` in place of
  `BatchVisits` for an unmarked scan.

- Prove that every function in [`dataframe_calendar`](dataframe_calendar/src/lib.rt)
  finishes, including parsers and paged calendar grids. The results and error
  handling are unchanged.

- Show how to [get the rows of a pandas merge](docs/named-joins.md#get-the-rows-of-a-pandas-merge),
  which matches missing keys with each other, and test the joins against its output.

- [Nested data](API.md#lists-and-structs) can cross JSON Lines, Arrow IPC
  and Parquet as exact decimal lists, two-level lists and records.
  The guide compares the supported shapes and null handling.

- Exchange lists of text, floating-point numbers and integers with
  [JSON Lines](docs/jsonl_list_types.md), [Arrow IPC](docs/arrow_list_types.md)
  and [Parquet](docs/parquet_list_types.md). Null lists, empty lists and
  null elements remain distinct.

- Carry an [exponentially weighted mean](API.md#exponentially-weighted-mean)
  over nullable Float64 columns across batches.

- Report pair counts and Pearson coefficients for nullable numeric columns
  with [`RecordBatch::correlations`](API.md#correlation-matrices).

- [Filter text with a bounded regular expression](examples/regex/README.md).
  The optional source crate supports ASCII literals, a Unicode scalar
  wildcard, repetition and absolute anchors.

- [Read integer pairs by key](docs/reading.md#read-integer-pairs-by-key)
  with `parquet::visit_filtered_i64`. On eligible files it skips unmatched
  payload data and the corresponding checksum checks.

- [Group ranks across batches](API.md#group-ranks-across-batches) retain
  the selected columns up to a caller-supplied row limit and resolve ties
  across files at finish.

- [Standalone lists and structs](API.md#lists-and-structs) preserve nullable
  items, empty lists and physical child rows beneath null parents.

- [Interpolate across batches](API.md#interpolate-across-batches) with
  `GroupInterpolation`. Validate coordinates in input order, then resolve
  one batch at a time from last to first.

- [Fixed-scale decimals](API.md#fixed-scale-decimals) support checked
  addition and nullable columns of up to 18 digits. Import minor units or
  [parse decimal text from CSV](examples/sales_ledger.rt) without rounding.

- [Combine Boolean expressions](docs/expressions.md#combine-conditions)
  with `and`, `or` and `not`. Filters keep true rows and drop false or
  unknown results.

- [Roll over local days and months](docs/time-windows.md#roll-by-local-day-or-month)
  with `temporal::local_window_clock` and grouped `TimeWindow`. Empty
  periods count toward the width even when no rows arrive.

- [Include empty calendar periods](docs/dates.md#resample-with-empty-periods)
  with `temporal::calendar_grid`. Page through local dates and reindex
  grouped results on the requested period starts.

- [Name a time zone](API.md#names-of-zones) in a timestamp column with
  `TimeZone::Named(ZoneName)`. Arrow and Parquet files keep the name, and
  PyArrow reads it. `temporal::with_zone` renames the zone and leaves the
  instants alone. Exhaustive matches on `TimeZone` need the new case, and
  `convert_zone` returns `AlreadyInZone` between two kinds of instant.

- [Group UTC events by local calendar periods](docs/dates.md#group-utc-events-by-local-day)
  with `temporal::local_buckets`. Use a zone resolver to account for
  clock changes and keep null timestamps in their own group.

- [Interpolate short gaps](API.md#linear-interpolation-by-group)
  with `DataFrame::interpolate_i32`. Each group uses its own
  observations and rejects repeated or decreasing coordinates.

- [Limit fills per group](API.md#limited-fills-by-group) with
  `GroupFill::forward` and `GroupFill::backward`. Each group keeps
  its own allowance across batches.

- [Convert UTC and local timestamps](docs/dates.md#convert-a-named-zone)
  with `temporal::convert_zone`. Choose a resolver, retain fractional
  units and nulls, and get the first failed row with its cause.

- [Rank typed rows](API.md#ranking-and-frequency) with
  `DataFrame::average_rank_by` and `DataFrame::percentile_rank_by`.
  Tied rows share the mean of their positions. Percentiles divide
  that mean by the row count.

- [Pivot named columns](API.md#pivot-named-columns) with `RecordBatch::pivot`.
  Set column and cell limits, reject repeated coordinates and fill
  missing combinations with typed nulls.

- [Unpivot named columns](API.md#unpivot-named-columns) with
  `RecordBatch::unpivot`. Set a cell budget and keep each observation,
  including missing measurements.

- [Reindex a batch](API.md#reindex-by-named-keys) on one or more explicit
  keys with `RecordBatch::reindex`. Repeat requests, fill missing matches
  with nulls and reject duplicate source keys.

- [Stack batches with different numeric widths](examples/meter_totals.rt)
  using `RecordBatch::concat_promoting`. The existing `concat` still
  requires exact types.

- [Parse dates and timestamps from nullable text columns](API.md#convert-a-text-column).
  A failed conversion reports the first invalid row, target type and parser error.

- [Choose a missing marker per field](API.md#missing-markers-in-typed-rows)
  in CSV row callbacks. Parse numbers, booleans, dates and timestamps
  while keeping the same text in unrelated labels.

- Inline the CSV field conversion and append helpers used by
  [typed batch scans](benches/workload-csv.md).

- [Filter and group a slice of record batches](docs/reports.md#group-in-memory-batches)
  with `GroupReport::aggregate_batches`. One report covers all batches
  and returns the keys followed by the requested aggregates in order.

- [Rank rows within each group](API.md#group-ranks-within-a-batch) in
  input order. Use `RecordBatch::group_min_rank` for competition ranks
  (1, 1, 3), `RecordBatch::group_dense_rank` for dense ranks (1, 1, 2)
  or `RecordBatch::group_average_rank` to average tied positions (1.5, 1.5, 3).

- [Sort a record batch](API.md#sorting-a-batch) by one or more named
  columns. Choose ascending or descending order for each key with
  `SortKey::Asc` and `SortKey::Desc`. By default nulls come first in
  ascending order and last in descending order. Use
  `RecordBatch::sort_by_many_with_nulls` to choose `Nulls::First` or
  `Nulls::Last` per key. Complete ties keep their input order.

## 0.4.0

Alexy Khrabrov contributed a `rat.toml` for each of the eight crates so
the [rat package manager](https://github.com/querygraph/rat) can resolve
their dependencies.

### Upgrading from 0.3.1

If you use `dataframe`, keep `use dataframe::DataFrame;` and the Bazel
target `@rattle_dataframe//:dataframe`. The names `lz4` and `zstd` also
stay the same.

If you import an inner crate directly, update its import and Bazel
target. Five crates now have a `dataframe_` prefix to keep their names
distinct from other packages.

| Previous name | New name |
| --- | --- |
| `frame` | `dataframe_frame` |
| `calendar` | `dataframe_calendar` |
| `codecs` | `dataframe_codecs` |
| `floats` | `dataframe_floats` |
| `texts` | `dataframe_texts` |

For example, if you imported `DataFrame` from `frame`, now write
`use dataframe_frame::DataFrame;` and depend on
`@rattle_dataframe//dataframe_frame:dataframe_frame`.

## 0.3.1

The code is the same as in 0.3.0. Long lines in ten proof files are wrapped, since
package registries reject lines of more than 1,000 characters. The release also has
an archive to download.

## 0.3.0

Every public function now has a proved contract for what it returns, and
for when it fails. The [proof coverage](API.md#proofs) describes each area
and the limits. 0.2.0 proved the results of the typed row methods and a part of the
named column methods. Expressions, named joins, windows, reports, time
windows, scans, text, dates and the file readers and writers had tests only.

### Changed

- The callbacks of the CSV, JSON Lines, Arrow, Parquet and scan readers no
  longer need `Unconditional`.
- These errors are different for bad input:
  - The Parquet writer checks shapes and limits before it writes anything,
    refuses timestamps in seconds with `UnsupportedType` and gives `Limit`
    for a page over 2,147,483,647 bytes.
  - The Parquet reader gives `InvalidPage` for run-length data that is
    malformed or too short, or that has a run header over 5 bytes.
  - The Arrow reader gives `LimitExceeded` for metadata that is too long
    and `InvalidBuffer` for dictionary indexes that are too short. The
    integer reader refuses duplicate column names with `InvalidMetadata`.
  - The JSON Lines reader refuses an empty string in a date or timestamp
    column. The final line keeps a carriage return if no line feed follows.
  - A reader that claims more bytes than it was lent gives `Io`.
- When input has several faults, a different one can be reported first. Reports
  give the earliest row, then the first calculation. Scans over files give
  a source's error before the query's own.
- For equal extremes such as `-0.0` and `0.0`, windows give the first one.
- Values and row order are otherwise the same as in 0.2.0.

### Speed

Compared with 0.2.0 on the same inputs, on one CPU under Rosetta:

- Joins on one text key take about 0.4x the time, two spread-out integer
  keys about 0.8x, and reading and writing JSON Lines less than 0.93x in
  13 of 14 cases.
- Resampling with only a sum takes 1.6x to 2.6x as long, and other
  resampling up to 1.2x.
- `group_sum_i64` takes 1.6x to 2.3x as long for up to 1,000 keys that lie far apart.
  With 1,024 nearby keys it is unchanged, and with a million keys it is faster.
- Backward as-of joins with few groups and dense times take 1.8x as long.
  With text keys they take 0.7x the time.
- Joins on several integer keys or dense integer keys take up to 1.45x as long.
- Filters of compact columns take 1.1x to 1.4x as long, and reading many
  small compressed or plain integer batches from Arrow up to 3.5x.
- Text methods `contains`, `upper` and `replace` take about 1.2x as long.
- Reading Snappy integers from Parquet takes 1.3x as long.
- Grouped and time windows use more memory.

[Against pandas and Polars](benches/paths.md#release-030), the fused filter
now takes 0.60 ms for a million rows, from 1.30 ms before the move to plain Rattle.

### Added

- `./run` can use a [compiler that you built](docs/getting-started.md#use-a-compiler-that-you-built)
  from Anthropic's source. Set `RATTLE_SOURCE` to the checkout.

## 0.2.0

- Rewrite the library, tests, examples and benchmarks in plain Rattle. No
  file uses the Rust dialect.
- Prove the whole library against bad indexes, integer overflow, bad shifts
  and lossy casts. Contracts now also cover sorting, grouping, `join`,
  ranks, frequencies, editing and filtering of named columns and null
  filling. The [proof coverage](API.md#proofs) lists what still has runtime
  tests only.
- Ask for `Drop` on row types and callbacks. Plain Rattle programs need
  `#[derive(Drop)]` on their own types. A proved program also shows that its
  callbacks accept every row. Visitors of CSV, JSON Lines, Arrow and Parquet
  batches need callbacks without a precondition.
- Declare `x86_64-linux`, Rattle's only official target. The proofs rely on
  64-bit integers. The community macOS port was untested before and is now
  unsupported.

- Read and write [Zstandard](docs/columnar.md#zstandard-compression) in
  Arrow IPC and Parquet. Add `Zstd` to matches on either `Compression` enum.
- Read [coerced Parquet timestamps](docs/dates.md) in their stored unit
  when the embedded Arrow schema records a finer precision with the same zone.
- Run the [taxi example](examples/fieldwork/) directly on the original
  Parquet files.
- Compare aligned join keys by value, process fixed-width nullable
  columns eight values at a time and select checked arithmetic once per
  column pair. See [timings by API](benches/paths.md) for gains and
  remaining costs, including joins that copy their output.
- Move the benchmark programs from `benchmarks/` to `benches/`.

## 0.1.1

- The local runner reserves 16 MiB for generic type tables by default.
  This reduced peak resident memory by [240 MiB in two reports](benches/memory.md)
  on Linux under Rosetta. Set [`RATTLE_TABLE_SPACE`](docs/getting-started.md#runtime-memory)
  in bytes for programs that need a larger table.
- The LZ4 cursor contract now has a distinct label, `take.bytes`. This
  resolves a packaging collision with the Parquet contract `take.read`.
  Both statements and the runtime behavior are unchanged.

## 0.1.0

First versioned release of Rattle DataFrame. The public module is
`rattle_dataframe` and the import is `dataframe`. The [consumer build](tests/consumer/)
shows a complete dependency declaration and library target.

### Data analysis

- Use [typed rows](docs/queries.md) for filtering, projections, joins,
  pivots, ranking and [statistics](docs/statistics.md).
- Work with nullable named columns using [expressions](docs/expressions.md),
  [selectors and conditions](docs/selectors.md), [text and categories](docs/text.md)
  and [compact fixed-width buffers](docs/compact.md).
- Run [lazy queries](docs/scans.md) over CSV, JSON Lines, Arrow IPC and
  Parquet. Combine [multiple sources](docs/files.md), apply [lookup joins](docs/file-joins.md)
  and aggregate [across batches](docs/reports.md).
- Analyze time series with [dates and timestamps](docs/dates.md),
  [grouped windows](docs/windows.md), [resampling](docs/time-windows.md)
  and [as-of joins](docs/asof.md).

### From the development branch

A grouped CSV query with an invalid reduction now returns its schema
error before reading the input. A valid query with a zero-row limit
still checks the CSV header.

[Dense filters](benches/retention.md) in lazy scans reuse owned
buffers. Borrowed filters still return an independent result.

For complete applications, run the [penguin and taxi reports](examples/fieldwork/).
The [benchmark suite](benches/README.md) includes
[elapsed time and peak memory](benches/fieldwork.md) on these reports. [Verification](docs/verification.md) separates checked
function contracts from runtime tests.

### Limitations

The tested environment is Linux x86-64 with AVX2. The file readers
support flat data and selected codecs. Zstandard and nested columns
are unsupported. Lookups and aggregation state must fit in memory.
See the [workflow comparison](ROADMAP.md#comparison-with-pandas-and-polars)
for other gaps.
