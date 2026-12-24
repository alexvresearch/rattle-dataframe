# Changelog

[Installation](docs/getting-started.md) · [Compatibility policy](docs/compatibility.md) · [Development history](docs/history.md)

## Unreleased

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
