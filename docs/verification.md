# Formal verification

[DataFrames for Rattle](README.md) · [Proof coverage](../API.md#proofs)

Rattle uses AnTT to check contracts on individual functions. A contract
describes what callers can rely on. For example, a successful lookup join
keeps each row of the left table in its original position, even if the
lookup table has no matching key.

## Read a contract

Consider a table of observations and a station directory. Station 9
is missing from the directory, and station 2 occurs twice in the input.

```rust
let observations = DataFrame::new(vec![2, 9, 2]);
let directory = DataFrame::new(vec![(2, "Pier"), (5, "Hill")]);
let joined = observations.left_join(&directory, |id| *id, |s| s.0).unwrap();
assert_eq!(joined.rows().len(), observations.len());
assert_eq!(joined.select(|pair| *pair.0).rows(), observations.rows());
assert_eq!(joined.rows()[1].1, None);
```

In [`DataFrame::left_join`](../dataframe_frame/src/lib.rt), the `count` postcondition
relates the two lengths. The `preserve` postcondition projects the joined
rows back to their left side and requires that sequence to equal the
input. Checking only the lengths would miss a result that shuffled the rows.

The `matches` postcondition uses the [join specification](../dataframe_frame/specs/Lib.antt).
The [loop invariant](../dataframe_frame/proofs/Invariants.antt) relates the rows already
produced to the rows still to be processed. The matching result depends on
the supplied key functions and comparator. The caller still chooses which
fields identify a station.

## Check the library

Run these commands from the repository root with Docker running.

```sh
./run prove
./run check
sh tests/interop/run.sh
```

- `./run prove` checks the library's contracts with Bazel and AnTT.
- `./run check` runs the test programs, command-line examples and documentation examples, then checks the proofs.
- `sh tests/interop/run.sh` exchanges Arrow and Parquet data with PyArrow and checks schemas, values and file metadata.

## Where the guarantees apply

The [coverage table](../API.md#proofs) lists the guarantees for each area.
For example, the filtered Parquet visitor proves the reversed-bounds
error and an upper bound of 16,384 on the count returned on success.
The code limits callbacks, but the proof does not track the calls or
their rows. Spill operations depend on the file system preserving the
written values. On main, `./run prove` also checks the optional regex
crate even when the application does not import it.

A contract is only as good as what it says, so two more things matter.
The specifications are written to be read: each `specs` folder defines a
result with plain list functions, apart from the code that computes it.
We also planted about 1,000 random bugs, one per function, and ran the
proofs on each. Every bug that changed a result was caught. The others
changed only speed, memory or a branch that can't run.

The Arrow, Parquet, LZ4 and Zstandard contracts state what bytes mean, as
we understand each format. Whether others agree is a question for tests.
[Independent fixtures](../tests/interop/fixtures.py) cover the file layouts,
and the [mixed-source test](../tests/interop/series.py) writes Parquet and
Arrow inputs with different field orders and integer widths. PyArrow then
checks the result after Rattle aligns, rolls, resamples and joins them.

The codecs are proved to write data that decodes to their input. For whole
Arrow, Parquet, CSV and JSON Lines files there is no such theorem yet. The
writer and the reader each have a contract, and tests cover the round trip.

The local runner compiles example programs with `--unproved`. Running an
example checks that input and its assertions. It does not prove the calling
program.
