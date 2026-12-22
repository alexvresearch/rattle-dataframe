#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
. ./tests/interop/pyarrow.sh
fixtures() {
    docker run --rm -i --platform linux/amd64 --network none --cap-drop ALL --read-only \
        -e PYTHONPATH=/deps ${3:+-e TEST_COMPRESSION=$3} -v "$arrow_deps:/deps:ro" -v "$PWD/tests/interop/${2:-fixtures}.py:/fixtures.py:ro" \
        "$arrow_image" python -B /fixtures.py "$1"
}
mkdir -p .work
cases=$(mktemp -d .work/interop.XXXXXX)
trap 'rm -f "$cases/input" "$cases/output"; rmdir "$cases"' EXIT
fixtures write </dev/null > "$cases/input"
./run tests/interop/convert.rt < "$cases/input" > "$cases/output"
fixtures check < "$cases/output"
fixtures example </dev/null > "$cases/input"
./run examples/convert.rt < "$cases/input" > "$cases/output"
fixtures verify < "$cases/output"
./run examples/convert.rt < "$cases/output" > "$cases/input"
fixtures verify < "$cases/input"
echo "ok Arrow to Parquet and back through examples/convert.rt"
fixtures write jsonl </dev/null > "$cases/input"
./run tests/interop/jsonl.rt < "$cases/input" > "$cases/output"
fixtures check jsonl < "$cases/output"
fixtures write series </dev/null > "$cases/input"
./run tests/interop/series.rt < "$cases/input" > "$cases/output"
fixtures check series < "$cases/output"
fixtures write compact </dev/null > "$cases/input"
./run tests/interop/compact.rt < "$cases/input" > "$cases/output"
fixtures check compact < "$cases/output"
fixtures write compact zstd </dev/null > "$cases/input"
./run tests/interop/compact.rt < "$cases/input" > "$cases/output"
fixtures check compact < "$cases/output"
fixtures write zstd </dev/null > "$cases/input"
./run tests/interop/zstd.rt < "$cases/input" > "$cases/output"
fixtures check zstd < "$cases/output"
