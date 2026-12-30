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

## Invoice independent orders

When each row already contains all parcels from one order, use the
[partition example](partitions.rt). A row is an order ID and a vector of
weights in grams. The worker sums the same tariff across that vector.
There is no grouping step. Equal IDs in two rows still yield two invoices.
For example, `[(8, []), (8, [0, 30000]), (2, [17])]` gives
`[(8, 0), (8, 60600), (2, 334)]` in cents.

By default use `orders.try_select(|row| invoice(row))` for a serial table.
For a bounded parallel call, pass `invoices(&pool, &orders, max_orders)`.
It returns `None` before dispatch when the order count exceeds the cap.
Otherwise it returns either `Some(Ok(bills))` in input order or
`Some(Err(failure))` for the first failing row. At that zero-based
`failure.index`, read `failure.error` as follows.

* `(id, None)` means the order has more than 4,096 parcels. Length is
  checked before any weight, even if the first parcel is overweight.
* `(id, Some(i))` gives the zero-based position of the first weight over
  30,000 grams in that order.

The total `invoice` contract uses an ordered fold. The loop accounts for
at most 60,300 cents per parcel, so the largest bill is 246,988,800 cents.
The same Bazel target above covers the fold and the adapter's ordered
success and failure contract. Only the adapter inherits the scheduler's
termination limitation.

The fold borrows the weights and keeps just an index and a running sum.
Each admitted call reads at most 4,096 weights per order and produces at
most `max_orders` bills. Allow for simultaneous temporary and merged
output vectors as in the parcel example, plus the preexisting input and
each concurrent caller. The order limit bounds logical work and output
count. It does not constrain input storage or enforce a byte budget.
Parallel splits between orders. A large order runs on one worker.

From the DataFrame root, run the independent checks and measurement.

```sh
sh examples/parallel/run.sh /path/to/rattle-parallel partitions
sh examples/parallel/run.sh /path/to/rattle-parallel partition-bench > orders.csv
```

Both modes compare with serial `try_select` using the original single-parcel
`price` function. Nested calls request one, two and four callers sharing
the corresponding pool. The checks cover exact and exceeded budgets,
empty orders, repeated IDs, and competing failures within and across rows.

The benchmark then times one caller at grain 16 using `invoice` in both
methods. For each of 64, 512 and 4,096 orders, balanced input puts 512
parcels in every order. Clustered input puts 4,096 parcels in each of the
first eighth of the orders and leaves the rest empty. Both use the same
sequence of grams cycling through 0 to 30,000. This tests how concentrating
work in a few adjacent rows affects scheduling.

After one warmup pair, eight pairs alternate the first method. Timing
includes producing the complete bill vector. Every sample checks all rows
outside the timer, and printing follows each group of pairs. Read the
288 CSV observations in pairs by requested budget, actual workers, order
count, shape and round. Compare parallel nanoseconds divided by serial
nanoseconds. Ratios below one favor the adapter on that workload.

### When to split the work

In the same translated Linux environment as the projection comparison,
four workers took less time than `try_select` in all 32 pairs at 512 and
4,096 orders. At 64 orders they took longer in all 16 pairs. Each cell
below gives the median of eight paired time ratios.

| Orders | Distribution | One worker | Two workers | Four workers |
| ---: | --- | ---: | ---: | ---: |
| 64 | Balanced | 0.64 | 1.47 | 1.77 |
| 64 | Clustered | 0.61 | 1.77 | 2.40 |
| 512 | Balanced | 0.64 | 0.59 | 0.44 |
| 512 | Clustered | 0.65 | 0.73 | 0.46 |
| 4,096 | Balanced | 0.64 | 0.50 | 0.24 |
| 4,096 | Clustered | 0.65 | 0.67 | 0.36 |

At 4,096 balanced orders, median elapsed time was 0.87 ms for
`try_select` and 0.21 ms for the four-worker adapter. Both call the
same invoice function. The one-worker adapter already takes less time
than `try_select`, so the improvement combines implementation differences
with the effect of adding workers. These inputs arrive partitioned.
Include any cost of grouping raw records when testing your own data.
The pool remains opt-in.

## Start with flat parcel rows

Use `flat_invoices(&pool, &parcels, max_rows, max_orders)` when a
`DataFrame<(usize, u32)>` holds one **order ID and weight in grams** per
row. Each adjacent run of equal IDs forms an order. For example,
`[(8, 0), (8, 30000), (2, 17), (8, 10)]` gives three invoices in order,
`[(8, 60600), (2, 334), (8, 320)]`. The last 8 starts a new order. Use
the pre-grouped input above if empty orders or adjacent orders with
identical IDs must stay separate.

An empty table fits two zero limits and yields an empty bill vector.
Exceeding either limit returns `None` before any billing, even if an
earlier row is overweight. For accepted tables the result uses the
same error convention as `invoices`. The index counts runs from zero.
An order over 4,096 rows fails on length before its weights are checked.
Otherwise a weight above 30,000 grams fails at its offset in the run.
The earliest failing run wins.

The row limit is checked before allocating an index. One serial pass
over IDs builds at most `max_orders` entries, each an ID and a borrowed
slice. It stops at the first row of an excess order. No parcel vector
is copied. Allow for index capacity, worker buffers, the merged bills
and other callers. The limits apply to logical counts. There is no
byte cap. The same Bazel target covers the run boundaries, limits,
invoice fold and ordered response. The pool still determines whether
a call returns.

```sh
sh examples/parallel/run.sh /path/to/rattle-parallel flat
sh examples/parallel/run.sh /path/to/rattle-parallel flat-bench > flat.csv
```

The [flat driver](flat.rt) times a single caller starting at the flat
table. The serial method detects runs while adding charges. The parallel
method includes forming the run index and collecting all bills. The
driver checks every bill after timing. At 64, 512 and 4,096 orders each
shape has 512 parcels per order on average. Balanced orders all have
512. Clustered input gives the first eighth 4,089 parcels each and
every remaining order one. Compare the eight alternating pairs per
configuration separately from the pre-grouped measurements above.

### When grouping pays off

With four workers in the translated Linux environment above, the adapter
won 31 of the 32 pairs at 512 and 4,096 orders and lost all 16 at 64.
The table gives median elapsed milliseconds for each method, including
the scan over the incoming rows.

| Orders | Balanced serial | Balanced pool | Clustered serial | Clustered pool |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 0.024 | 0.033 | 0.025 | 0.036 |
| 512 | 0.181 | 0.136 | 0.158 | 0.136 |
| 4,096 | 1.384 | 0.898 | 1.413 | 0.872 |

For small batches start with the serial walk. For larger batches compare
both approaches on your host with your order sizes. These are successful
invoices from a single caller. The timings say little about early errors,
other machines or pools shared with competing work.
