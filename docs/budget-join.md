# Join with a bounded right index

On main, use `RecordBatch::join_with_budget` for an inner, left, semi or
anti join on a single nullable Int64 key. It takes the same left and right
name pairs and options as `join_with`, plus the index allowance in bytes and
an unused filename in a private directory.

```rust
use dataframe::{BudgetJoinError, JoinOptions, NamedJoin, RecordBatch};
use std::path::Path;

#[unconfined]
fn deliveries(orders: &RecordBatch, events: &RecordBatch, scratch: &Path)
    -> Result<RecordBatch, BudgetJoinError>
{
    let options = JoinOptions::new(NamedJoin::Left)
        .suffix("_event")
        .max_output_rows(250_000);
    orders.join_with_budget(events, &[("id", "order_id")], options, 65_536, scratch)
}
```

The call returns one materialized batch. Duplicate matches appear in left
order and then right order. Semi and anti keep each qualifying left row once.
Nulls match only with `.nulls_equal(true)`. The usual name resolution,
suffix handling, shared key and payload rules apply.

## Storage

On the supported 64-bit target the index uses 16 bucket heads (128 bytes)
and one eight-byte link per right row. At least 136 bytes are required.
For the example, up to 8,176 right rows fit. With more, the join keeps the
heads and writes the links directly to the file, one word at a time.
No resident link vector is allocated in that case. Budget separately for
the input batches, output position vectors and output columns, metadata,
allocator overhead, system I/O and fixed local variables. The output row
cap limits expansion independently of index storage.

The join indexes rows from last to first. Candidate links move forward,
so no sort or resident duplicate list is required. Matching compares the
actual cells, including nullness. A hot bucket can require a seek and read
for every candidate on every probe, up to a full right scan per left row.
Prefer a resident join when memory permits.

## Errors and cleanup

Key names, types and output names are validated first. Normal join errors
are wrapped in `BudgetJoinError::Join`. Right and full joins give
`Join(JoinError::UnsupportedKind(kind))`. Multiple key pairs or a non-Int64
key give `UnsupportedKeys`. An insufficient allowance gives
`IndexBudget(bytes)`. With a valid layout, storage setup precedes probing.
An output-limit error returns no partial table.

Use a private, stable parent directory. Only the file branch touches the
supplied path. It creates a new file exclusively and removes the directory
entry before writing any links. Pre-existing files remain untouched. The
handle closes on success and on returned errors. A failed unlink may leave
an empty file. Creation, removal, write, flush, seek, short-read and invalid
link errors return `Storage`. A link must point strictly forward within
the right table or mark the end. This cannot detect every corrupt link.

For a resident index the contract specifies the exact link vector, probe
sequence and materialization result. The [resident equality theorem](../proofs/ResidentJoin.antt)
compares that result with `join_with` for a valid single Int64 layout,
matching column heights and a supported kind. Errors from the ordinary
join are wrapped in `BudgetJoinError::Join`. The probe follows at most
one link per right row and allocates no additional index.

For a spilled join, the [file theorem](../proofs/FileTrace.antt)
uses the same layout and size premises. It also needs each decoded link
to agree with the word for its slot. At right row `j`, slot
`right.len() - 1 - j` should contain the previous head of that bucket
when `j` was inserted. This condition applies on every visit, including
a repeated read of the same slot. Unvisited slots have no condition.

The contract records those visits inside the proof. The program keeps
no read log or second index. A collision consumes a link. A deciding
Semi or Anti match and a rejected emission stop before the next read.
For an output-limit error the proof includes the last partial probe.
If every decoded link agrees and storage succeeds, the result agrees
with `join_with`, including that error. All `Storage` outcomes fall
outside this claim, including setup, seek, short-read and invalid-link
failures. The file API supplies no read-after-write guarantee. A corrupt
but forward-pointing link can pass validation and violate the premise.

Run `./run tests/budget_join.rt` to compare memory and disk results.
The [Linux short-write test](../tests/spill_fault/README.md) checks the
public error and cleanup when the index file can grow by only 0 to 23
bytes, then checks the successful 24-byte case.
