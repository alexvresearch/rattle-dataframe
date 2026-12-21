#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
image=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
deps=rattle-dataframe-pyarrow27
docker run --rm --platform linux/amd64 --cap-drop ALL -v "$deps:/deps" "$image" sh -ec '
    PYTHONPATH=/deps python -c "import pyarrow as pa; assert pa.__version__ == \"27.0.0\"" 2>/dev/null ||
    python -m pip install --only-binary=:all: --no-cache-dir --target=/deps --upgrade pyarrow==27.0.0
'
fixtures() {
    docker run --rm -i --platform linux/amd64 --network none --cap-drop ALL --read-only \
        -e PYTHONPATH=/deps -v "$deps:/deps:ro" -v "$PWD/tests/interop/fixtures.py:/fixtures.py:ro" \
        "$image" python -B /fixtures.py "$1"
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
