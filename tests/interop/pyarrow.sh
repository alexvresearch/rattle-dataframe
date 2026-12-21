#!/bin/sh
# Source this file to provision the pinned PyArrow volume.
arrow_image=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
arrow_deps=rattle-dataframe-pyarrow27
docker run --rm --platform linux/amd64 --cap-drop ALL -v "$arrow_deps:/deps" "$arrow_image" sh -ec '
    PYTHONPATH=/deps python -c "import pyarrow as pa; assert pa.__version__ == \"27.0.0\"" 2>/dev/null ||
    python -m pip install --only-binary=:all: --no-cache-dir --target=/deps --upgrade pyarrow==27.0.0
'
