#!/bin/sh
# Build this optional consumer offline with a local checkout of Time Zones.
set -eu
if [ "$#" != 1 ]; then
    echo "Usage: $0 /path/to/rattle-timezones" >&2
    exit 2
fi
zones=$(cd "$1" && pwd -P)
cd "$(dirname "$0")/../.."
. ./toolchain.sh
. ./crates.sh
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R "$zones/src" "$stage/timezones"
cp examples/timezones/main.rt crates.sh "$stage/"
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
        rattle "$@" $(links) "timezones=$PWD/timezones/lib.rt,core,os,std" \
            "app=$PWD/main.rt,core,os,std,dataframe,timezones"
        exec "$PWD/app"
    '
