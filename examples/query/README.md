# Run prepared SQL on a record batch or a collection of files

This optional example on main uses [Query 0.3.0](https://github.com/alexvresearch/rattle-query/tree/v0.3.0).
The DataFrame and Query libraries build independently. The adapter imports both.

From the DataFrame root, with a local checkout of that tag, run

```sh
sh examples/query/run.sh /path/to/rattle-query
```

The [program](main.rt) prepares one statement and varies its lower bound.

```sql
SELECT site, temp, id FROM readings WHERE id >= ? AND id < ? ORDER BY id
```

For bounds 2 and 9 the IDs are 2, 5 and 8. The last site is missing. For
9 and 9 the same columns have zero rows. The program compares each result
with a direct Query call on a separately built table.

## Set a row budget before running SQL

The [file example](files.rt) combines two CSV readings, a Parquet row with
a missing temperature and an in-memory row. It supplies a schema with
`id` before `temp`, even though the CSV has the opposite order. Counting
non-null temperatures for IDs 2 and 3 gives one reading each.

```rust
let mut rows = Collection::new(schema, max_rows)?;
let scanned = Scan::new().visit_files(schema, files, |part| rows.push(part));
rows.finish(scanned)
```

Use the returned batch with `execute`. Pass the result of `visit_files`
to `finish` so a late read or schema error reaches the caller.

1. `Collection::new` checks the target column types before any file opens.
   An empty scan produces a typed, zero-row batch.
2. `push` checks the total row count before concatenating each whole batch.
   If the next batch would exceed the cap, it discards the prefix, records
   `FileError::OverBudget(max_rows)` and returns false to stop the scan.
   A batch that exactly fills the budget still permits the next file to
   open. Extra rows and later read errors must be detected.
3. `finish` returns the first collection error, a scan failure with its file
   index when available, or the full batch in source order.

The cap bounds rows retained by the collector. A reader can decode a batch
before the callback sees it. Size individual batches and Parquet row groups
for available memory. Variable-width values, the Query copy, intermediates
and output rows also need space. A SQL `LIMIT` applies after collection.

## Conversions

- `table(name, &batch)` copies all columns in order. Every missing value
  becomes `Cell::Null`. The first unsupported input reports its name and type.
- `execute(&statement, name, &batch, &params, max_pairs)` calls
  `Statement::run` on that single table. Query receives the original positional
  cells, validates inputs and applies its join pair limit. A SQL error retains
  the original problem and byte position.
- `batch(&result)` converts the Query table to a `RecordBatch`. SQL result
  aliases become field names. Use distinct aliases for repeated expressions.
  DataFrame validates the names and column lengths after conversion.

| DataFrame column | Query kind |
| --- | --- |
| Int64 | Int |
| Float64 | Float |
| Utf8 | Text |
| Boolean | Bool |
| Date32 | Date |
| Timestamp in UTC microseconds | Timestamp |

A decimal result fails even if it has no rows. A mismatched value or a date
or timestamp outside years 1 through 9999 reports its column, zero-based row
and expected kind. Only SQL null becomes a missing value.

The [adapter](src/lib.rt) materializes the input and result in memory.
The pair limit applies to joins and leaves input and output sizes unbounded.

## Check the adapter contracts

The [collection specification](specs/Collection.antt) covers each operation on
the collector. The example tests the file reader and callback together at
runtime. The [conversion specification](specs/Lib.antt) uses Query's column constructors and
statement semantics and DataFrame's batch validation. Check this module
separately from the executable with the [Rattle toolchain](../../docs/verification.md).

```sh
cd examples/query
bazel build //:dataframe_query \
  --override_module=rattle=/path/to/rattle \
  --override_module=rattle_dataframe="$(cd ../.. && pwd)" \
  --override_module=rattle_query=/path/to/rattle-query
```

The public contracts describe returned values and errors. The DataFrame
methods for reading a batch's columns, inspecting a column's type and
constructing a batch give no general guarantee of termination or freedom
from panics. The adapter makes no such guarantee for calls through them.
The day widening, empty column creation, cell append and result column
conversion helpers have separate totality checks. The command that runs
the example checks the assertions at runtime with proofs disabled.
