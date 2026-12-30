#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p .work
work=$(mktemp -d .work/docs.XXXXXX)
trap 'rm -f "$work/quickstart.rt" "$work/query.rt" "$work/examples.rt"; rmdir "$work"' EXIT

# The two complete programs can be copied directly from the guides.
program() {
    awk '/^```rust$/ { body = 1; next } /^```$/ && body { exit } body' "$1"
}
program README.md > "$work/quickstart.rt"
diff -u examples/quickstart.rt "$work/quickstart.rt"
program docs/getting-started.md > "$work/query.rt"
./run "$work/query.rt"

# Give each shorter example its own scope, as in the getting started guide.
awk '
    BEGIN { print "use dataframe::DataFrame;\nfn main() {" }
    /^```rust$/ { body = 1; print "{"; next }
    /^```$/ && body { body = 0; print "}"; count++; next }
    body { print }
    END {
        if (body || !count) exit 1
        print "println!(\"ok " count " guide and API examples\");\n}"
    }
' API.md docs/csv.md docs/queries.md docs/statistics.md docs/joins.md docs/columnar.md docs/jsonl_list_types.md docs/jsonl_structs.md docs/arrow_list_types.md docs/arrow_list_layers.md docs/arrow_decimal_lists.md docs/arrow_structs.md docs/parquet_structs.md docs/parquet_list_types.md docs/expressions.md docs/dates.md docs/reading.md docs/scans.md docs/reports.md docs/text.md docs/selectors.md docs/windows.md docs/named-joins.md docs/file-joins.md docs/budget-join.md docs/spilling-groups.md docs/asof.md docs/compact.md docs/files.md docs/time-windows.md docs/jsonl.md docs/verification.md > "$work/examples.rt"
./run "$work/examples.rt"
