#!/bin/sh
set -eu
cd "$(dirname "$0")/../examples"

status=0
../run example prove >/dev/null 2>&1 || status=$?
test "$status" -eq 2

sales=$(../run sales.rt)
printf '%s\n' "$sales"
test "$sales" = "$(printf 'Unmatched: 5\nRegion Unknown: 11\nRegion West: 30')"
