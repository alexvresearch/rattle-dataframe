#!/bin/sh
# Run from any directory. Only the final JSON document goes to stdout.
set -eu
cd "$(dirname "$0")/../.."
. ./toolchain.sh
. ./crates.sh
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
export COPYFILE_DISABLE=1
set -- src crates.sh benches/margin/margin.rt
for crate in $names; do set -- "$@" "$crate/src"; done
tar -cf "$stage/source.tar" "$@"
with_rattle sh -ec '
    tar --no-same-owner --warning=no-unknown-keyword -xf -
    . ./crates.sh
    set -- build --unproved --table-space "$1" --crate-name app --output "$PWD/app" \
        --library-crates core,os,access,heap,global,alloc,std -O3
    for dep in core os access heap global alloc std; do
        set -- "$@" "$dep=$RATTLE_HOME/lib/std/$dep/$dep.rti"
    done
    rattle "$@" $(links) "app=$PWD/benches/margin/margin.rt,core,os,std,dataframe,$all" >&2
    exec cat "$PWD/app"
' sh "${RATTLE_TABLE_SPACE:-16777216}" < "$stage/source.tar" > "$stage/run-margin"
chmod +x "$stage/run-margin"
cp benches/margin/margin.rt benches/margin/paired.py "$stage/"
python_image=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
tar -cf "$stage/test.tar" -C "$stage" run-margin margin.rt paired.py
docker run --rm --pull never --platform linux/amd64 --network none --cap-drop ALL \
    --cpuset-cpus=0 --memory 1800m --read-only --tmpfs /tmp:exec,mode=1777,size=1024m \
    -i -e "HOST=${HOST_DESCRIPTION:-$(uname -sm)}" "$python_image" sh -ec '
        cd /tmp
        tar --no-same-owner --warning=no-unknown-keyword -xf -
        exec timeout 450 python -B paired.py
    ' < "$stage/test.tar"
