#!/bin/sh
# Compare two builds of the same report, changing only the generic table limit.
set -eu
cd "$(dirname "$0")/.."
test -f .work/fieldwork/penguins.csv || { echo "Run sh examples/fieldwork/prepare.sh first" >&2; exit 1; }
work=$(mktemp -d .work/tables.XXXXXX)
trap 'rm -f "$work/16" "$work/256"; rmdir "$work"' EXIT
for cap in 256 16; do
    RATTLE_TABLE_SPACE=$((cap * 1024 * 1024)) ./run build-fieldwork
    cp .work/bench/fieldwork "$work/$cap"
done
docker run --rm --network none --cap-drop ALL --platform linux/amd64 \
    -v "$PWD/$work:/reports:ro" -v "$PWD/.work/fieldwork:/data:ro" \
    -v "$PWD/benchmarks/memory.py:/memory.py:ro" \
    python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 \
    python -B /memory.py
