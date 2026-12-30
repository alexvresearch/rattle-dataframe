# Sum a CSV scan under a group budget

Use `Scan::sum_csv_spilling` for one nullable Int64 key and one
nullable Int64 sum. Give it a fresh filename in a private directory
you control. Keep that directory and the path stable during the call.

```rust
use dataframe::Scan;
use dataframe::csv::CsvType;
use std::path::Path;

let schema = [("store", CsvType::Int64), ("change", CsvType::Int64)];
let mut input = &b"store,change\n9,4\n2,-3\n9,5\n2,1\n7,\n"[..];
// Use a new directory for this example. Only one group fits in memory.
std::fs::create_dir("/tmp/df-spill-example").unwrap();
let out = Scan::new().sum_csv_spilling(
    &mut input, &schema, 2, "store", "change", "net", 32,
    Path::new("/tmp/df-spill-example/store-sums"),
);
std::fs::remove_dir("/tmp/df-spill-example").unwrap();
let out = out.unwrap();
assert_eq!(out.int64("store").unwrap(), &[Some(9), Some(2), Some(7)]);
assert_eq!(out.int64("net").unwrap(), &[Some(9), Some(-2), None]);
```

This runs the same scan steps and input projection as
`group_by(&["store"], &[Agg::sum("change", "net")])` followed by
`collect_csv`. Keys keep first appearance order. Null keys form one
group. Null values contribute nothing and an all-null group stays
null. Each retained row is added immediately, so an overflow reports
the output alias and zero-based row after filtering and limits. Later
cancellation cannot hide it. Use the same batch size when comparing
errors because CSV decoding takes place before each batch is delivered.

`SpillGroupError::Scan` wraps scan and report errors. Other column
types give `Unsupported(column)` during schema binding, including on
an empty input. The signature accepts exactly one key and sum.

## Memory and disk

Fewer than 32 bytes gives `Budget(bytes)` before the reader is touched.
The first `min(bytes / 32, 65536)` distinct groups occupy one fixed
allocation. Each later group occupies 32 bytes in the scratch file.
Repeated keys update an existing slot. Lookup scans the resident prefix
and, on a miss, searches the file one record at a time. Worst-case work
is proportional to rows times distinct groups. This suits a small number
of groups beyond the cap or frequent hits on the first groups.

The budget covers requested persistent group storage. Allow separately
for a fixed transfer record, I/O scratch, allocator overhead, the scan's
own operators and input batches, and the two output columns. The final
result needs room for every distinct key.

The call attempts exclusive creation and immediate unlink before
scanning. A preexisting file is never truncated. If a handle is
unavailable, the scan can finish within its resident allowance.
The first group that needs disk then gives `Storage`. A failed seek,
read, write or flush also aborts the operation without returning a
partial table. Dropping the handle releases the unlinked file on
success and error. If the operating system refuses the initial unlink,
an empty file can remain at the supplied name.

The [grouping proof](../proofs/PagedSum.antt) compares the ordered
updates with resident sums and the first overflow. It assumes the keys
appear in first-seen order and the counts fit. For a complete report it
also assumes the spilled suffix reads back in order with its values
intact or reports the modeled error. The public contract checks the
suffix lengths. It cannot establish the file contents.

The [differential tests](../tests/spill_group_csv.rt) cover skew,
cross-batch overflow and occupied paths. The [Linux short-write
test](../tests/spill_fault/README.md) checks each file length below 64
bytes and the successful 64-byte case, including cleanup.
