#!/bin/sh
# Run from the repository root. Supply a fresh output directory.
set -eu
FIX="$PWD/tests/spill_fault"
OUT=${1:?expected output directory}
. ./crates.sh
set -- build --unproved --table-space "${RATTLE_TABLE_SPACE:-16777216}" \
  --crate-name app --output "$OUT/spill_fault" \
  --library-crates core,os,access,heap,global,alloc,std
for dep in core os access heap global alloc std; do
    set -- "$@" "$dep=$RATTLE_HOME/lib/std/$dep/$dep.rti"
done
rattle "$@" $(links) "app=$FIX/spill_fault.rt,core,os,std,dataframe${all:+,$all}"
