#!/bin/sh
# Build this optional consumer offline with a local checkout of Query.
set -eu
if [ "$#" != 1 ]; then
    echo "Usage: $0 /path/to/rattle-query" >&2
    exit 2
fi
peer=$(cd "$1" && pwd -P)
cd "$(dirname "$0")/../.."
. ./toolchain.sh
. ./crates.sh
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R "$peer/src" "$stage/query"
cp examples/query/main.rt examples/query/files.rt crates.sh "$stage/"
cp -R examples/query/src "$stage/adapter"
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
        rattle "$@" $(links) "query=$PWD/query/lib.rt,core,os,std" \
            "dataframe_query=$PWD/adapter/lib.rt,core,os,std,query,dataframe,dataframe_calendar" \
            "app=$PWD/main.rt,core,os,std,dataframe,query,dataframe_query"
        exec "$PWD/app"
    '
