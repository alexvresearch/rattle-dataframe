# Price a parcel manifest in parallel

The [example](main.rt) compares `DataFrame::try_select` with an optional
[adapter](src/lib.rt) for independent rows. A parcel costs 300 cents plus
two cents per gram up to 30,000 grams. A heavier parcel rejects the whole
manifest. The table already exists in memory. The adapter imports the
typed row crate directly and leaves the DataFrame library independent of
Parallel.

## Run the comparison

From the DataFrame root on main, use a local Git checkout containing
[Parallel eef7088](https://github.com/alexvresearch/rattle-parallel/tree/eef7088f47d8dc3dfc2b24f78c51fbb805bc87ee)
and the [usual toolchain](../../docs/getting-started.md).

```sh
sh examples/parallel/run.sh /path/to/rattle-parallel
```

The runner reads that exact revision with `git archive`. It leaves the
peer checkout alone. The driver requests one, two and four workers.
At each budget it uses nested joins to run the same number of independent
callers on one pool. It checks every returned row and both fields of each
error against a serial traversal. Cases include empty input, repeated IDs,
grain boundaries, exact and exceeded limits, and failures in different
partitions. The pool may run jobs serially.

## Handle the three outcomes

Pass `project` a pool, a borrowed manifest of `(usize, u32)` pairs
(parcel ID and grams), and the maximum number of rows for this call.

| Result | Meaning |
| --- | --- |
| `None` | The manifest exceeds the row limit. No projection starts, even if the first parcel is invalid. |
| `Some(Ok(rows))` | Ordered pairs of ID and cents. Move the vector into `DataFrame::new(rows)`. An empty manifest fits a zero limit. |
| `Some(Err(failure))` | `failure.index` is the lowest failing zero-based row position. `failure.error` is its parcel ID. No partial sheet is returned. |

For example, `[(80, 100), (42, 30001), (1, 40000)]` fails at row 1
with ID 42 when the limit is three. A limit of two rejects it before
checking weights. Serial `try_select` stops immediately on failure.
Other partitions can still run on the pool. Use a pure projection when
only the returned rows and first error should matter.

The limit applies to **each caller**. An accepted call borrows its input
and returns at most that many output pairs. Worker buffers and the ordered
result can coexist. Budget for those temporary values, allocator slack,
partition metadata and concurrent callers. There is no byte cap or streaming
input here.

## Check the caller contract

The standalone Bazel module uses local overrides. From its directory on
Linux with a bootstrapped Rattle checkout, set `RATTLE_SOURCE` to the
compiler module and `PARALLEL` to the clean Parallel checkout at the
revision above. Use absolute paths.

```sh
cd examples/parallel
bazel build --override_module=rattle="$RATTLE_SOURCE" \
  --override_module=rattle_dataframe="$(cd ../.. && pwd)" \
  --override_module=rattle_parallel="$PARALLEL" //:parcel_projection
```

The caller contract describes the tariff, the row limit, and how each
answer follows a traversal in input order through the first error. It
inherits the scheduler's lack of a termination guarantee. The program
itself runs with `--unproved`. Its serial comparison is a runtime check.

## Measure a crossover

```sh
sh examples/parallel/run.sh /path/to/rattle-parallel bench > parcels.csv
```

On an idle machine, record the CPU limits, compiler and host alongside the
CSV. The optimized driver runs the checks first. Then a single caller
prices 1,024, 16,384 and 262,144 valid rows at each budget, with grain 16.
Each pair has one warmup round and eight measured rounds. Method order
alternates. Timings include constructing the output table. Input generation,
pool setup, checking the entire result and printing are outside the clock.
Compare paired times at each size and actual worker count. For cheap rows
the serial path can cost less than scheduling and collecting partitions.

### When to keep this serial

This tariff is too cheap to benefit from a worker pool on the machine
tested. With two or four workers, the adapter took longer in all 48
paired comparisons. Keep `try_select` for this workload.

| Rows | Two workers | Four workers |
| ---: | ---: | ---: |
| 1,024 | 5.1× | 9.2× |
| 16,384 | 1.9× | 2.7× |
| 262,144 | 1.2× | 1.2× |

Each entry is the median of eight ratios of adapter time to serial time.
The one-worker adapter spent about two thirds of the serial time at the
two smaller sizes and about the same time at 262,144 rows. This is a
comparison of two implementations running on one worker.

These measurements used the [pinned image](../../toolchain.sh) on an
Apple M4 Pro with an eight-CPU Colima VM, translating Linux x86-64 with
Rosetta. Repeat the comparison with the actual projection and deployment
CPU before choosing a pool.
