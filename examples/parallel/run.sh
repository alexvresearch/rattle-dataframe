#!/bin/sh
# Use a committed Parallel snapshot without adding it to the DataFrame library.
set -eu
if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
    echo "Usage: $0 /path/to/rattle-parallel [check|bench|partitions|partition-bench|flat|flat-bench]" >&2
    exit 2
fi
mode=${2:-check}
case "$mode" in
    check|bench) program=main.rt ;;
    partitions|partition-bench) program=partitions.rt ;;
    flat|flat-bench) program=flat.rt ;;
    *) echo "expected check, bench, partitions, partition-bench, flat or flat-bench" >&2; exit 2 ;;
esac
peer=$(cd "$1" && pwd -P)
pin=eef7088f47d8dc3dfc2b24f78c51fbb805bc87ee
cd "$(dirname "$0")/../.."
. ./toolchain.sh
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
mkdir "$stage/parallel"
git -C "$peer" archive "$pin" src layout/src mapping/src inplace/src owning/src searching/src sorting/src streams/src > "$stage/peer.tar"
tar -xf "$stage/peer.tar" -C "$stage/parallel"
cp -R examples/parallel/src "$stage/adapter"
cp "examples/parallel/$program" "$stage/main.rt"
for crate in dataframe_frame dataframe_floats; do
    cp -R "$crate/src" "$stage/$crate"
done
COPYFILE_DISABLE=1 tar -cf - -C "$stage" main.rt adapter parallel dataframe_frame dataframe_floats |
    with_rattle sh -ec '
        tar --no-same-owner --warning=no-unknown-keyword -xf -
        mode=$1
        set -- build --unproved -O3 --crate-name app --output "$PWD/app" \
            --library-crates core,os,access,heap,global,alloc,std
        for dep in core os access heap global alloc std; do
            set -- "$@" "$dep=$RATTLE_HOME/lib/std/$dep/$dep.rti"
        done
        p=$PWD/parallel
        compiler=$RATTLE_HOME/rattle/compiler
        rattle "$@" \
            "limits=$compiler/limits/src/lib.rt,core,os,std" \
            "pool=$compiler/pool/src/lib.rt,core,os,std,limits" \
            "layout=$p/layout/src/lib.rt,core,os,std" \
            "mapping=$p/mapping/src/lib.rt,core,os,std,pool" \
            "inplace=$p/inplace/src/lib.rt,core,os,std,pool" \
            "owning=$p/owning/src/lib.rt,core,os,std,pool,inplace" \
            "searching=$p/searching/src/lib.rt,core,os,std,pool,layout" \
            "sorting=$p/sorting/src/lib.rt,core,os,std,pool,inplace" \
            "streams=$p/streams/src/lib.rt,core,os,std,pool,mapping" \
            "parallel=$p/src/lib.rt,core,os,std,pool,layout,mapping,inplace,owning,searching,sorting,streams" \
            "dataframe_floats=$PWD/dataframe_floats/lib.rt,core,os,std" \
            "dataframe_frame=$PWD/dataframe_frame/lib.rt,core,os,std,dataframe_floats" \
            "parcel_projection=$PWD/adapter/lib.rt,core,os,std,dataframe_frame,parallel,mapping" \
            "app=$PWD/main.rt,core,os,std,dataframe_frame,parallel,parcel_projection" >&2
        exec "$PWD/app" "$mode"
    ' sh "$mode"
