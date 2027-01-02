#!/bin/sh
# Every production crate must be included, even if the root does not import it.
set -eu
cd "$(dirname "$0")/.."
. ./crates.sh
targets=$(proof_targets)
for build in */BUILD.bazel; do
    crate=${build%/BUILD.bazel}
    [ -f "$crate/src/lib.rt" ] || continue
    printf '%s\n' "$targets" | grep -Fx "//$crate:$crate" >/dev/null || {
        echo "Missing proof target for $crate" >&2
        exit 1
    }
done
printf '%s\n' "$targets" | grep -Fx '//:dataframe' >/dev/null
