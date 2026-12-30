#!/bin/sh
# Build the optional page consumer offline against local Compression sources.
set -eu
if [ "$#" != 1 ]; then
    echo "Usage: $0 /path/to/rattle-compression" >&2
    exit 2
fi
peer=$(cd "$1" && pwd -P)
cd "$(dirname "$0")/../.."
. ./toolchain.sh
. ./crates.sh
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp examples/list_pages/*.rt crates.sh "$stage/"
cp -R examples/list_pages/src "$stage/adapter"
cp -R src "$stage/"
for crate in $names; do
    mkdir "$stage/$crate"
    cp -R "$crate/src" "$stage/$crate/"
done
for crate in compression_codecs compression_lz4 compression_zstd compression_pages; do
    cp -R "$peer/$crate/src" "$stage/$crate"
done
COPYFILE_DISABLE=1 tar -cf - -C "$stage" . |
    with_rattle sh -ec '
        tar --no-same-owner --warning=no-unknown-keyword -xf -
        . ./crates.sh
        set -- build --unproved --crate-name app --output "$PWD/app" \
            --library-crates core,os,access,heap,global,alloc,std
        for dep in core os access heap global alloc std; do
            set -- "$@" "$dep=$RATTLE_HOME/lib/std/$dep/$dep.rti"
        done
        set -- "$@" "compression_codecs=$PWD/compression_codecs/lib.rt,core,os,std"
        for dep in compression_lz4 compression_zstd; do
            set -- "$@" "$dep=$PWD/$dep/lib.rt,core,os,std,compression_codecs"
        done
        rattle "$@" $(links) \
            "compression_pages=$PWD/compression_pages/lib.rt,core,os,std,compression_codecs,compression_lz4,compression_zstd" \
            "list_pages=$PWD/adapter/lib.rt,core,os,std,dataframe" \
            "app=$PWD/main.rt,core,os,std,dataframe,compression_pages,list_pages"
        exec "$PWD/app"
    '
