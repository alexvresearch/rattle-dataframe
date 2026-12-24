# The compiler that ./run uses. By default that is a container image which the Rattle
# community built from anthropics/rattle. Set RATTLE_SOURCE to your own checkout, with a
# compiler that you bootstrapped in it, and neither that image nor Docker is used.
image=ghcr.io/rattle-tools/rattle@sha256:63a26ab8cb51849f2247d9e47f4b2af3a6fcb786e558e908f761bcdba9cdddc8

if [ -n "${RATTLE_SOURCE-}" ]; then
    if [ "$(uname -sm)" != 'Linux x86_64' ]; then
        echo 'RATTLE_SOURCE needs x86-64 Linux, like the compiler itself' >&2
        exit 1
    fi
    if [ -d "$RATTLE_SOURCE/rattle/compiler" ]; then RATTLE_SOURCE=$RATTLE_SOURCE/rattle; fi
    if [ ! -x "$RATTLE_SOURCE/build/rattle" ]; then
        echo "no compiler at $RATTLE_SOURCE/build/rattle. Run bootstrap.sh in that checkout first" >&2
        exit 1
    fi
    RATTLE_SOURCE=$(cd "$RATTLE_SOURCE" && pwd -P)
    export RATTLE_SOURCE
fi

# Runs a command in an empty folder that has the compiler and the standard library.
with_rattle() {
    if [ -z "${RATTLE_SOURCE-}" ]; then
        docker run --rm -i --network none --cap-drop ALL --platform linux/amd64 "$image" "$@"
        return
    fi
    library=$(library_from_source) || return
    (
        work=$(mktemp -d)
        trap 'rm -rf "$work"' EXIT
        mkdir -p "$work/home/bin" "$work/home/lib" "$work/app"
        ln -s "$RATTLE_SOURCE" "$work/home/rattle"
        ln -s "$RATTLE_SOURCE/build/rattle" "$work/home/bin/rattle"
        ln -s "$library" "$work/home/lib/std"
        cd "$work/app"
        RATTLE_HOME=$work/home PATH=$work/home/bin:$PATH "$@"
    )
}

# Runs Bazel in this folder with the compiler from RATTLE_SOURCE.
bazel_from_source() {
    command=$1
    shift
    bazel "$command" --override_module=rattle="$RATTLE_SOURCE" \
        --experimental_convenience_symlinks=ignore "$@"
}

# Compiles the standard library and prints the folder that holds it.
library_from_source() {
    bazel_from_source build --show_result=0 --output_groups=code @rattle//library/core \
        @rattle//library/os @rattle//library/access @rattle//library/heap \
        @rattle//library/global @rattle//library/alloc @rattle//library/std >&2 || return
    echo "$(bazel_from_source info bazel-bin)/external/rattle+/library"
}

# Checks the proofs of these targets in this folder.
prove_from_source() {
    bazel_from_source build "$@"
}
