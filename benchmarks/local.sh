#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

"$PWD/run" build-benchmark
python_image=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
version=$(cksum < benchmarks/requirements.txt | awk '{print $1}')
deps=rattle-dataframe-py312-amd64-$version
docker run --rm --platform linux/amd64 --cap-drop ALL \
    -v "$deps:/deps" -v "$PWD/benchmarks/requirements.txt:/requirements.txt:ro" \
    "$python_image" sh -ec '
        if [ ! -f /deps/ready ]; then
            python -m pip install --no-cache-dir --only-binary=:all: \
                --target /deps --upgrade -r /requirements.txt
            touch /deps/ready
        fi
    ' >&2
revision=
if git rev-parse --verify HEAD >/dev/null 2>&1 &&
    [ -z "$(git status --porcelain -- src run benchmarks)" ]; then
    revision=$(git rev-parse HEAD)
fi
exec docker run --rm --platform linux/amd64 --network none --cap-drop ALL \
    --read-only --tmpfs /tmp:rw,noexec,nosuid \
    -e "RATTLE_REVISION=$revision" -e "RATTLE_HOST_ARCH=$(uname -m)" \
    -v "$PWD/benchmarks/compare.py:/compare.py:ro" \
    -v "$PWD/.work/bench/query:/query:ro" \
    -e PYTHONPATH=/deps -v "$deps:/deps:ro" \
    "$python_image" python -B /compare.py --binary /query "$@"
