# Getting started

[DataFrames for Rattle](../README.md) · [Documentation](README.md) · [API reference](../API.md#rows)

## Run the first query

Start Docker with support for Linux x86-64 and AVX2. On Apple silicon, the
supported Docker build runs under translation. The untested community macOS port
is outside the supported configuration. The [runner](../run) downloads a pinned
[Rattle toolchain](https://github.com/rattle-tools/rattle-toolchain) on first use.
It compiles the program with `--unproved` and runs it inside a container.
Use `./run prove` for the [contract checks](verification.md).

```sh
git clone --branch v0.4.0 https://github.com/alexvresearch/rattle-dataframe.git
cd rattle-dataframe
./run
```

The [temperature example](../examples/quickstart.rt) groups six readings by city
and computes the minimum, maximum and mean. The rows come back in city order.

```text
city  min  max  mean
Bern   14   16    15
Lima   19   22  20.5
Oslo    8   12    10
```

## Use a compiler that you built

By default `./run` uses a [container image](https://github.com/rattle-tools/rattle-toolchain)
that the Rattle community built from
[anthropics/rattle at 3237c14](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56).
You don't have to trust that build. Bootstrap the compiler from the same
revision and point `RATTLE_SOURCE` at the checkout. Programs, tests and proofs
then run without Docker. The [benchmarks](../benches/README.md) still need it.

This needs x86-64 Linux with AVX2. The [bootstrap](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source)
takes four to six hours on 12 cores and needs 32 GiB of memory, rustup, gcc
and Bazelisk installed as `bazel`.

```sh
git clone https://github.com/anthropics/rattle.git
git -C rattle checkout 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd rattle/antt && rustup target add x86_64-unknown-linux-musl)
(cd rattle/rattle && ./bootstrap.sh)
export RATTLE_SOURCE=$PWD/rattle
```

This path was tested with the official source at that revision and the compiler
binary from the image. The full bootstrap has not been run for this library.

From this repository, run a program and check the proofs.

```sh
./run
./run prove
```

`RATTLE_SOURCE` needs v0.3.0 or later. The first run also compiles the standard library, and the
first proof check covers the logic and the standard library too. `--data` still needs
the container, because programs read it at `/data`.

## Runtime memory

`./run` sets aside 16 MiB for the executable's generic type tables.
The [Rattle compiler](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/REFERENCE.md#generic-code-is-compiled-once)
defaults to 256 MiB. On the tested Apple silicon Docker setup that
reservation contributes to resident memory even before the first query.
This limit controls type metadata, independent of the number of data rows.

If a larger program exhausts its table space, the runtime can stop with
`SIGTRAP`. Restore the compiler default with
`RATTLE_TABLE_SPACE=268435456 ./run query.rt`. This setting affects
programs and benchmarks compiled by the runner. A downstream executable
chooses its own limit. The Bazel proof target is unchanged.

## Run a guide example

Save this program as `query.rt` in the repository root.

```rust
use dataframe::DataFrame;

fn main() {
    let readings = DataFrame::new(vec![("Bern", 14), ("Lima", 22), ("Oslo", 12)]);
    let warm = readings.filter(|row| row.1 >= 14);
    assert_eq!(warm.rows(), &[("Bern", 14), ("Lima", 22)]);
}
```

```sh
./run query.rt
```

A successful assertion produces no output. To read local files, run
`./run --data ./input query.rt` with an existing input directory.
The program sees it read-only at `/data`. Both paths are relative to
the caller's working directory. See the [complete reports](../examples/fieldwork/).

To try an example from the
[guides](README.md#user-guide) or the [API reference](../API.md), replace the
body of `main` with the code in that example. Keep the import at the top.

## Add the library to a Rattle project

Start with a project that already builds against `@rattle`. The tested
toolchain uses Rattle revision `3237c1496`. Its exact container digest is
pinned in [toolchain.sh](../toolchain.sh). Clone `rattle-dataframe` beside the project,
then add this dependency to the project's `MODULE.bazel`.

```starlark
bazel_dep(name = "rattle_dataframe", version = "0.4.0")
local_path_override(
    module_name = "rattle_dataframe",
    path = "../rattle-dataframe",
)
```

In the target's `BUILD.bazel`, add `"@rattle_dataframe//:dataframe"` to
`deps` alongside `"@rattle//library/std"`. Import `dataframe::DataFrame` as in
the example above. The [library target](../BUILD.bazel) includes its
[AnTT specifications](../specs/Lib.antt).

The [consumer project](../tests/consumer/) shows all three files. Run
`./run consumer` in the library checkout to build that separate module
offline once the image is cached. The runner sets
`--override_module=rattle="$RATTLE_HOME/rattle"` inside the container.
For a local Bazel build, keep your root project's existing Rattle override.
A path override always uses the files at that path, even if the checkout
moves to another version.

## Next steps

Try [reading CSV](csv.md) for data from a file, or [querying rows](queries.md)
to work with data already in memory.
