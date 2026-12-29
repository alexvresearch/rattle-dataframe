#!/bin/sh
# Build the standalone cursor example with the local DataFrame source.
set -eu
cd "$(dirname "$0")/../.."
. ./toolchain.sh
. ./crates.sh
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R examples/database/src "$stage/adapter"
cp examples/database/main.rt crates.sh "$stage/"
cp -R src "$stage/"
for crate in $names; do
    mkdir "$stage/$crate"
    cp -R "$crate/src" "$stage/$crate/"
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
        rattle "$@" $(links) "dataframe_database=$PWD/adapter/lib.rt,core,os,std,dataframe" \
            "app=$PWD/main.rt,core,os,std,dataframe,dataframe_database"
        exec "$PWD/app"
    '
