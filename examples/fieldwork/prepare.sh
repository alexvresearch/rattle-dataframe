#!/bin/sh
# Fetch source data once, verify it, and transcode the TLC files for the native reader.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .work/fieldwork
(
    cd .work/fieldwork
    fetch() {
        name=${1##*/}
        if [ ! -f "$name" ]; then
            curl --fail --location --proto '=https' --retry 2 -o "$name.part" "$1"
            mv "$name.part" "$name"
        fi
    }
    fetch https://raw.githubusercontent.com/allisonhorst/palmerpenguins/8957207b78d6ccd1b4654a9dd9c9041b657478ab/inst/extdata/penguins.csv
    fetch https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv
    fetch https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2024-01.parquet
    fetch https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2024-02.parquet
    if command -v sha256sum >/dev/null; then
        sha256sum -c ../../examples/fieldwork/SHA256SUMS
    else
        shasum -a 256 -c ../../examples/fieldwork/SHA256SUMS
    fi
)
. ./tests/interop/pyarrow.sh
docker run --rm --platform linux/amd64 --network none --cap-drop ALL \
    --user "$(id -u):$(id -g)" -e PYTHONPATH=/arrow -v "$arrow_deps:/arrow:ro" \
    -v "$PWD/.work/fieldwork:/data" -v "$PWD/examples/fieldwork:/scripts:ro" \
    "$arrow_image" python -B /scripts/prepare.py
