#!/bin/sh
# Compare the same optimized program against the last copying scan and this checkout.
set -eu
cd "$(dirname "$0")/.."
baseline=08cfaa84f01660dbe47a51977a32f3ab42660333
mkdir -p .work/bench
work=$(mktemp -d .work/bench/retention.XXXXXX)
trap 'rm -rf "$work"' EXIT
. ./toolchain.sh
. ./crates.sh
# The baseline has its own runner, which keeps benchmarks in another folder.
mkdir -p "$work/before/benchmarks" "$work/after/benches"
git archive "$baseline" run src > "$work/tree.tar"
tar -xf "$work/tree.tar" -C "$work/before"
cp benches/retention.rt "$work/before/benchmarks/query.rt"
cp -R run toolchain.sh crates.sh src $names "$work/after/"
cp benches/retention.rt "$work/after/benches/query.rt"
for side in before after; do "$work/$side/run" build-benchmark; done
printf 'revision,pass,keep_percent,text,ns\n'
for side in before after after before; do
    docker run --rm --platform linux/amd64 --network none --cap-drop ALL --cpuset-cpus 0 \
        -v "$PWD/$work/$side/.work/bench/query:/query:ro" "$image" /query > "$work/out"
    awk -v side="$side" 'BEGIN { OFS="," } { print side, int((NR-1)/8), $1, $2, $3 }
        END { if (NR != 64) exit 1 }' "$work/out"
done
