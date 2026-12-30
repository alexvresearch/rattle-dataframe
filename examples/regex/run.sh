#!/bin/sh
# Compile the source-only companion crate alongside DataFrame.
set -eu
cd "$(dirname "$0")/../.."
. ./toolchain.sh
. ./crates.sh
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp examples/regex/main.rt crates.sh "$stage/"
cp -R src "$stage/"
for crate in $names dataframe_regex; do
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
        rattle "$@" $(links) "dataframe_regex=$PWD/dataframe_regex/src/lib.rt,core,os,std" \
            "app=$PWD/main.rt,core,os,std,dataframe,dataframe_regex"
        exec "$PWD/app"
    '
