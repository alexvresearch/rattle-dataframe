#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

binary=query
driver=compare
case "${1-}" in
    --ranking) binary=ranking; driver=ranking; shift; "$PWD/run" build-ranking ;;
    --workflows|--scan|--queries|--shapes|--pipelines|--series|--fieldwork)
        binary=${1#--}
        driver=$binary
        shift
        . ./tests/interop/pyarrow.sh
        "$PWD/run" "build-$binary"
        ;;
    *) "$PWD/run" build-benchmark ;;
esac
python_image=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
version=$(cksum < benches/requirements.txt | awk '{print $1}')
deps=rattle-dataframe-py312-amd64-$version
docker run --rm --platform linux/amd64 --cap-drop ALL \
    -v "$deps:/deps" -v "$PWD/benches/requirements.txt:/requirements.txt:ro" \
    "$python_image" sh -ec '
        if [ ! -f /deps/ready ]; then
            python -m pip install --no-cache-dir --only-binary=:all: \
                --target /deps --upgrade -r /requirements.txt
            touch /deps/ready
        fi
    ' >&2
revision=
if git rev-parse --verify HEAD >/dev/null 2>&1 &&
    [ -z "$(git status --porcelain -- src run benches examples/fieldwork)" ]; then
    revision=$(git rev-parse HEAD)
fi
set -- "$python_image" python -B /compare.py --binary /query "$@"
if [ "$binary" = shapes ]; then
    # Compile the same workload and optimization level against both source trees.
    baseline=3dff42213eef8701eab333030b6c550f8b81e121
    (
        old=$(mktemp -d .work/bench/previous.XXXXXX)
        trap 'rm -rf "$old"' EXIT
        git archive "$baseline" src > "$old/source.tar"
        tar -xf "$old/source.tar" -C "$old"
        cp run toolchain.sh "$old/"
        # That revision was a single crate.
        cat > "$old/crates.sh" <<'EOF'
names=
all=
links() { echo "dataframe=$PWD/src/lib.rt,core,os,std"; }
EOF
        mkdir "$old/benches"
        cp benches/shapes.rt "$old/benches/"
        "$old/run" build-shapes
        mv "$old/.work/bench/shapes" .work/bench/shapes-before
    )
    set -- -v "$PWD/.work/bench/shapes-before:/before:ro" -e "RATTLE_BASELINE=$baseline" "$@"
fi
if [ "$binary" = queries ] || [ "$binary" = shapes ] || [ "$binary" = pipelines ]; then
    set -- -v "$PWD/benches/scan.py:/scan.py:ro" "$@"
fi
if [ "$binary" = fieldwork ]; then
    test -d .work/fieldwork || { echo "Run sh examples/fieldwork/prepare.sh first" >&2; exit 1; }
    set -- -v "$PWD/.work/fieldwork:/data:ro" "$@"
fi
if [ "$binary" = series ] || [ "$binary" = fieldwork ]; then
    set -- -v "$PWD/benches:/bench:ro" "$@"
fi
if [ "$binary" != query ] && [ "$binary" != ranking ]; then
    set -- -e PYTHONPATH=/deps:/arrow:/bench -v "$arrow_deps:/arrow:ro" "$@"
else
    set -- -e PYTHONPATH=/deps "$@"
fi
exec docker run --rm --platform linux/amd64 --network none --cap-drop ALL \
    --read-only --tmpfs /tmp:rw,noexec,nosuid \
    -e "RATTLE_REVISION=$revision" -e "RATTLE_HOST_ARCH=$(uname -m)" \
    -v "$PWD/benches/$driver.py:/compare.py:ro" \
    -v "$PWD/.work/bench/$binary:/query:ro" \
    -v "$deps:/deps:ro" "$@"
