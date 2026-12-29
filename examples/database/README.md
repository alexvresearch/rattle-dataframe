# Read database cursor pages

This optional module on main converts row-oriented database results to
`RecordBatch` values. Supply a cursor for a query you have already issued.
The [example](main.rt) uses scripted replies so it runs without a server.

From the DataFrame checkout, run `sh examples/database/run.sh`. The program
reads IDs 9 and 2, followed by another 9 on the next page. It checks the
result order, nulls and close count. A second run stops after the first
batch and leaves the following driver error unread.

## Connect a driver

Use the `Cursor` trait and `stream` function in [main.rt](main.rt) as an
example of the caller side. The [reader](src/lib.rt) needs the expected
DataFrame schema and a positive maximum row count per fetch.

1. Fetch at most `reader.max_rows()` rows. Return `Ok(None)` at end of
   input, `Err(message)` for a driver failure or `Ok(Some(page))` for a
   nonempty page. Include the ordered field names and types on every page.
2. Call `reader.decode(reply)`. Only a complete, valid page reaches the
   visitor. The example closes the cursor on end of input, error or a
   visitor returning false. Already delivered pages remain with the caller.
3. Use the driver's own transaction and cleanup policy. The example
   assumes infallible close and ordinary returns. It has no panic handler.

| Driver kind | DataFrame column |
| --- | --- |
| Integer | Int64 |
| Float | Float64 |
| Text | Utf8 |
| Boolean | Boolean |

Use `Cell::Null` for missing values. Report exact decimals as
`Kind::Decimal(scale)` or `Cell::Decimal(units, scale)` and unsupported
types as `Other`. All three are rejected. A decimal is never rounded to a
float. Names, order and types must match the schema on every page.

The reader rejects empty and oversized pages before checking field count.
It checks each column in order, from its metadata through its rows.
`Width(row, actual)` and `WrongCell(row, column)` use zero-based positions
within that page. The row cap bounds each accepted page. It cannot limit
driver allocations, variable-length text or batches retained by a visitor.

## Check the conversion contracts

From this directory use the [proof toolchain](../../docs/verification.md).

```sh
bazel build //:dataframe_database \
  --override_module=rattle=/path/to/rattle \
  --override_module=rattle_dataframe="$(cd ../.. && pwd)"
```

The [specification](specs/Lib.antt) describes each reply, the ordered cells
of each output column and the first conversion error. The executable checks
the fetch order and close behavior at runtime. The proof covers the reader
module only. It makes no claim about the driver or the database.
