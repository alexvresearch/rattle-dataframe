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

In [`DataFrame::left_join`](../frame/src/lib.rt), the `count` postcondition
relates the two lengths. The `preserve` postcondition projects the joined
rows back to their left side and requires that sequence to equal the
input. Checking only the lengths would miss a result that shuffled the rows.

The `matches` postcondition uses the [join specification](../frame/specs/Lib.antt).
The [loop invariant](../frame/proofs/Invariants.antt) relates the rows already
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

Use the [coverage table](../API.md#proofs) to check a specific method.
For instance, `group_sum` has a contract for checked integer addition.
The specialized `group_sum_i64` uses separate code and [runtime tests](../tests/integer.rt).

For Arrow, Parquet, LZ4 and Zstandard, the proofs cover byte reads, sizes
and staying in bounds on damaged input. Whole-file compatibility
is tested with [independent fixtures](../tests/interop/fixtures.py).
The [mixed-source test](../tests/interop/series.py) writes Parquet and
Arrow inputs with different field orders and integer widths. PyArrow
then checks the result after Rattle aligns, rolls, resamples and joins
the batches. [Named joins](../tests/named_join_reference.rt) also have a
nested-loop reference. These checks are runtime tests. The AnTT contracts
do not cover equivalence of these queries.

The local runner compiles example programs with `--unproved`. Running an
example checks that input and its assertions. It does not prove the calling
program.
