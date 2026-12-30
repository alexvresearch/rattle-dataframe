# Contributing to DataFrames for Rattle

A useful bug report includes a small input, a runnable query, the result you expected and the result you got. For a file format issue, include the producer and version. Use synthetic data when the original file is private.

## Run the library

Start Docker with Linux x86-64 and AVX2 support. The first run downloads the pinned Rattle toolchain. Run these commands from the repository root.

To check with your own build of the compiler instead of the pinned image,
set [`RATTLE_SOURCE`](docs/getting-started.md#use-a-compiler-that-you-built).

```sh
./run
./run tests/rows.rt
./run check
```

The first command runs the [temperature example](examples/quickstart.rt). The second runs one test program. The last runs the complete test suite, command-line examples, documentation examples and the AnTT build. To check only the proofs, run `./run prove`.

Run `./run test-optimized` to repeat the runtime tests with `-O3`.
This executes the same programs as `./run test`. Use `./run prove` for proofs.

For changes to grouped scans, joins or scratch files, also run the
[Linux short-write checks](tests/spill_fault/README.md). They force
every shorter file length in two small queries and check cleanup.

Run `./run consumer` after changing the public Bazel target, the module
version or the import instructions. The [example consumer](tests/consumer/)
builds in a separate module against the current checkout. For changes
to file queries, the [public data reports](examples/fieldwork/) provide
a second check against independent results and two other engines.

## Make a change

1. Fork the repository and branch from `main`.
2. Add a regression case in `tests/`. Each top-level `.rt` test is an executable program. Run it with `./run tests/your_test.rt`.
3. Update the implementation and [API reference](API.md) together. Include ordering, empty input, null handling and errors where relevant.
4. Run `./run check`. In the pull request, explain the behavior change, include a small example and list the checks you ran.

For documentation changes, run `sh tests/docs.sh`. It checks the README program against [the quick start](examples/quickstart.rt) and runs the Rattle examples in the [user guide](docs/README.md) and API reference. Each short example runs inside its own block with `DataFrame` imported.

For Arrow or Parquet changes, run `sh tests/interop/run.sh`. It exchanges files with PyArrow and compares schemas and values. Add fixtures in [tests/interop](tests/interop/) when extending the supported formats.

For verified operations, check the contracts in the source, the specifications in each `specs` folder and the loop invariants in each `proofs` folder. [crates.sh](crates.sh) lists the crates. Keep the guarantees in [Proofs](API.md#proofs) aligned with what AnTT checks.

For performance changes, compare the same inputs on the same machine before and after your change. Include the command, software versions and raw results. See [Benchmarks](benches/README.md#reproduce-locally).
