# Compatibility and support

[Installation](getting-started.md) · [Changelog](../CHANGELOG.md) · [Roadmap](../ROADMAP.md)

## Pin a release

Use a release tag and keep the compiler image pinned alongside it.
The [runner](../run) uses Rattle revision `3237c1496` in a Linux x86-64 image.
[toolchain.sh](../toolchain.sh) pins the image digest.
The host must support AVX2 directly or through translation.
The public Bazel target is `@rattle_dataframe//:dataframe`. The Rattle
import is `dataframe`.

During `0.x`, patch releases preserve the documented public signatures,
row ordering, null rules, and supported file layouts within a minor
series. A bug fix can change an incorrect answer or reject invalid
input. The [changelog](../CHANGELOG.md) will call out such changes.
Breaking API changes and required toolchain upgrades go into minor
releases with migration notes. There is no binary compatibility promise
across compiler revisions. Rebuild from source when changing either pin.

## Choose a representation

| If you need | Start with | Boundary |
| --- | --- | --- |
| Compile-time field checks, custom predicates or typed pivots | [DataFrame](queries.md) | Your row type defines missing values and keys. |
| Expressions over named columns, joins and grouped reductions | [RecordBatch](columnar.md) | Columns share a length. The schema is checked at runtime. |
| A report larger than one input batch | [Scan](scans.md) and [GroupReport](reports.md) | Aggregation state grows with the number of distinct keys. The right side of a lookup join stays in memory. |
| Dense storage for nullable numbers, dates or Booleans | [CompactBatch](compact.md) | Fixed-width fields only. Packing an existing table allocates a new set of buffers. |

## Check a migration from v0.4.0

Run the same [consumer](../tests/representations.rt) with each checkout.
It uses only public imports. From the newer checkout, with the
[v0.4.0 source](https://github.com/alexvresearch/rattle-dataframe/tree/aafc03bde613f8493f01a4a024314c98a634fe70)
in a sibling directory named `frame-0.4.0`, run

```sh
../frame-0.4.0/run "$PWD/tests/representations.rt"
./run tests/representations.rt
```

The input has five station readings in order, `6, null, 0, 9, -1`.
The two positive readings come from station 7 in different Parquet row
groups. Each representation must return 6 then 9. The fixture also gives
each error case two possible failures so a change in priority is visible.

| Representation | What the consumer checks | First failure on invalid input |
| --- | --- | --- |
| Typed rows | The predicate treats a missing reading as zero. Filtering preserves row order. | Joining a directory with keys `2, 7, 7, 2` reports `DuplicateKey(7)`, the first repeated key. |
| Named batch | Only a true comparison passes. Both selected fields retain their `Int64` type. | Projecting `station, missing, also_missing` reports `BatchError::UnknownColumn("missing")`. |
| Compact batch | Packing and unpacking preserve the null at index 1. Filtering returns the same batch as the named query. | Packing text followed by binary reports `CompactError::UnsupportedType(DataType::Utf8)`, even for all-null columns. |
| Parquet scan | Each row group produces one match. The projection puts `value` before `station`. | Dividing by the readings first reports `ScanError::Expr(ExprError::DivisionByZero(0))`. Index 0 starts the second group, the third row of the file. |

For a single-thread performance baseline, see the [CSV and Parquet
reports](../benches/fieldwork.md#december-2026-replay). Those measurements
use revision `2b30ab6` on one logical CPU under x86-64 translation. The
five-row consumer above checks behavior only.

## Port a workflow

When translating a [pandas analysis](https://pandas.pydata.org/docs/getting_started/intro_tutorials/index.html)
or a [Polars query](https://docs.pola.rs/user-guide/getting-started/),
check these choices against a small known answer.

- **Identity and order.** Make row identifiers explicit columns. A grouped
  report emits keys in first-observed order. Compare reports by key when
  another engine emits a different order.
- **Missing data.** In typed CSV batches, an empty `Utf8` field stays an
  empty string. Empty fields of other types become null.
  Decide whether a marker like `NA` is a missing measurement or a real
  label before conversion. `Agg::size` counts rows and `Agg::count`
  counts present values. Null group keys form a group.
- **Joins.** Repeated lookup keys can multiply rows. Validate a unique
  dimension before joining if each input row should appear once. Check
  [null equality and output limits](named-joins.md) explicitly.
- **Time.** Choose a [time unit and zone](dates.md). Use naive or UTC
  timestamps, or name a zone to show instants in. Daylight-saving rules are outside
  this release.
- **Files.** [Arrow IPC and Parquet](columnar.md) support a flat subset.
  Both read and write [Zstandard](columnar.md#zstandard-compression). Nested columns still need preprocessing.
  [JSON Lines](jsonl.md) accepts flat objects. The [multi-file schema](files.md)
  rejects unexpected columns and fills absent fields with typed nulls.
- **Memory.** A visitor can discard each batch after use. Collecting
  batches retains them. A Parquet row group, a large lookup or many
  groups can still dominate memory. To spill explicitly, use
  [`Scan::sum_csv_spilling`](spilling-groups.md) or
  [`RecordBatch::join_with_budget`](budget-join.md). Supply an unused path
  in a private directory. Other operations can still exceed available memory.

The [workflow comparison](../ROADMAP.md#comparison-with-pandas-and-polars)
lists remaining gaps. [Formal verification](verification.md) describes
what the proofs cover. Agreement with other programs' files relies on
interoperability tests.
