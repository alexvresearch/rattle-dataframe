# Column expressions, window size and input distribution

[All benchmarks](README.md) · [500k pipelines](pipelines-500k.json) · [200k paired runs](shapes-200k.json) · [1M rerun](queries-recheck-1m.json)

Group count changed which engine finished first. With 128 interleaved
groups, Polars had the lowest median for lag, cumulative sum and rolling
mean. With 4,096 groups, Rattle had the lowest median. Rattle also
finished first for a two-column JSON Lines reduction. Polars used less
peak process memory in every 500k case.

## Five queries on 500,000 rows

Values are median repeat times in milliseconds with the minimum and
maximum of eight rounds. Lower is faster.

| Query | Rattle | pandas | Polars |
| --- | ---: | ---: | ---: |
| Select, fill and choose | 2.931 (2.792–3.122) | 4.140 (3.935–4.636) | 1.453 (1.168–2.629) |
| 128 groups, width 8 | 21.230 (20.843–22.152) | 87.305 (83.326–89.038) | 19.297 (18.305–19.980) |
| 4,096 groups, width 8 | 26.184 (25.466–29.699) | 201.280 (189.803–300.326) | 50.225 (47.537–54.792) |
| 128 groups, width 128 | 22.389 (21.763–23.191) | 88.099 (82.604–89.142) | 19.064 (17.808–19.783) |
| Read and sum JSON Lines | 60.946 (60.298–63.332) | 486.081 (471.338–505.894) | 129.216 (128.053–133.677) |

### Peak resident memory

Median Linux `VmHWM` in MiB through the first result, including process
startup, libraries, input preparation and validation.

| Query | Rattle | pandas | Polars |
| --- | ---: | ---: | ---: |
| Select, fill and choose | 311.8 | 178.4 | 123.3 |
| 128 groups, width 8 | 260.7 | 235.0 | 151.6 |
| 4,096 groups, width 8 | 262.8 | 242.7 | 149.6 |
| 128 groups, width 128 | 261.1 | 238.7 | 151.4 |
| Read and sum JSON Lines | 259.5 | 440.9 | 125.0 |

Increasing group count by 32× at width 8 added 2.16 MiB to Rattle's
peak. Increasing width by 16× at 128 groups added 0.39 MiB. These
differences include allocator and runtime effects. They do not measure
the exact size of a partition or queue.

- **Selection.** Select two columns with the `v_` prefix, fill a missing
  value from the backup and map values below 500 to zero. Rattle copies
  the selected columns and materializes the filled column. The driver
  checks column order, the sum and a position-weighted sum.
- **Windows.** Compute lag one, cumulative sum and a trailing mean over
  two interleaved integer keys. Each frame includes its current row and
  can start short. Rattle creates one state and updates it in blocks of
  16,384. Input generation and checking each block fall outside the
  timer. pandas and Polars start with the full table and produce
  row-aligned results. Checks include missing lag count and weighted
  totals for all three outputs. The mean check rounds to 1/65,536.
- **JSON Lines.** Open a cached 16,228,117-byte file containing nullable
  signed integers and escaped multilingual strings. Count and sum
  present scores. Rattle streams batches. pandas and Polars materialize
  tables. The driver checks every decoded value and label, the native
  read byte count and aggregate checksums. Validation time is excluded.
  The reader supports flat objects with an explicit schema.

## How input distribution changes performance

The same [workload](shapes.rt) ran against [3dff422](https://github.com/alexvresearch/rattle-dataframe/tree/3dff42213eef8701eab333030b6c550f8b81e121)
and [e628d8c](https://github.com/alexvresearch/rattle-dataframe/tree/e628d8c1ca475dc9e2f64bcd564f97a04c7492e1).
Each case has 200,000 rows. The last column is the median of the eight
paired time ratios, before divided by after. Values over 1 favor the
new revision.

| Input | Before (ms) | After (ms) | Paired ratio |
| --- | ---: | ---: | ---: |
| 40 groups | 6.048 (5.646–6.319) | 6.554 (6.188–6.676) | 0.94× |
| 52,921 groups, cyclic order | 15.238 (15.039–15.320) | 11.895 (11.364–12.201) | 1.29× |
| 52,921 groups, shuffled | 37.331 (34.999–39.045) | 13.886 (13.243–15.655) | 2.68× |
| 39,038 groups, skewed | 16.270 (15.831–16.689) | 9.297 (9.084–9.969) | 1.73× |
| Prefix, repeated ASCII | 7.306 (7.140–7.355) | 3.234 (3.165–3.340) | 2.26× |
| Prefix, unique multilingual | 23.275 (22.652–23.498) | 20.106 (19.489–20.239) | 1.17× |
| Length, repeated ASCII | 8.740 (8.559–9.015) | 6.890 (6.774–7.002) | 1.27× |
| Length, unique multilingual | 28.443 (27.750–29.898) | 28.845 (28.394–30.029) | 0.98× |

**Grouping.** The [key index](../src/report/keys.rt) now hashes the
complete nullable tuple. The previous ordered tree compared the tuple
against other keys while searching. A separate output vector preserves
first appearance in both versions. Shuffling the same 52,921 groups
more than doubled the old median. The hash index reduced the cost of that
change. On 40 groups the newer median was 0.51 ms higher. The ranges
overlap, so the small case shows no clear improvement.

Each report returns sums, valid counts and means. The key columns have
independent null masks. The table counts distinct keys after masking.
The skewed case assigns 80% of rows to four keys before masking. The
[driver](shapes.py) checks a digest of every ordered result cell against
a Python calculation, including nulls and exact floating-point mean bits.

**Text.** The [expression evaluator](../src/expr/text.rt) processes
consecutive edits and the final predicate or length in a single pass.
Trimming can borrow a slice. ASCII case conversion can reuse scratch
storage. The previous implementation built whole intermediate columns.
Both versions operate on ordinary nullable `Utf8`.

The prefix query trims, lowercases and tests for `m`. The length query
replaces `a` with `ae`, uppercases and counts Unicode scalar values.
Each runs on eight repeated strings and on unique, variable-length,
multilingual strings. Unicode mapping and replacement still allocate.
The unique-string length measurements overlap and show no clear gain.

## Rerun of the million-row queries

The [previous measurement](queries.md) used the same inputs. These are
fresh results on e628d8c. The paired runs above provide the direct revision
comparison with alternating execution order.

| Query | Rattle (ms) | pandas (ms) | Polars (ms) |
| --- | ---: | ---: | ---: |
| Selective Parquet scan | 0.530 (0.452–0.568) | 5.632 (5.315–5.819) | 3.343 (2.936–4.261) |
| Two-key report | 38.313 (37.608–39.933) | 32.105 (30.440–33.520) | 22.109 (20.494–23.166) |
| Prefix on Utf8 | 18.073 (17.584–18.988) | 25.272 (24.082–25.999) | 33.826 (32.494–34.822) |

The Parquet file is sorted by ID. An early limit collects just 512
matching scores. The reader fetched 302,081 of 48,068,403 bytes. The
[layout test](../tests/query_layouts.rt) also checks data where every
group overlaps the filter. No equivalent I/O saving is implied there.
The two-key report still trails both peers on 217 groups. The new
ordinary string path finished ahead of both on the repeated prefix
query. This comparison includes no pre-encoded dictionary.

## Reproduce

```sh
./run benchmark --pipelines --rows 500000 --batch 16384 --rounds 8 > /tmp/pipelines.json
./run benchmark --shapes --rows 200000 --batch 16384 --rounds 8 > /tmp/shapes.json
./run benchmark --queries --rows 1000000 --batch 16384 --rounds 8 > /tmp/queries.json
```

The paired command needs the Git object for 3dff422. It compiles both
source trees with the same current driver and `-O3`. The [pipeline
driver](pipelines.py) and [Rattle program](pipelines.rt) use the same
CPU affinity and sampling protocol as the [query driver](queries.py).

Linux x86-64 Docker ran locally under Rosetta on an Apple M4 Pro.
Each process used one logical CPU. Python 3.12.16, pandas 3.1.2, Polars
2.2.0 and PyArrow 27.0.0 were installed. Translation and process startup
affect these measurements. Native multicore results can differ.

Each engine runs twice per fresh process. The first call measures initial
execution after setup. The second is the repeat. Order rotates or alternates
each round. One warmup round is checked and discarded before the eight
measured rounds. The three runs checked 792 executions including warmups.
The raw files include first-call samples, repeat samples, memory, load
and binary and driver digests. These measurements predate the subsequent
floating-point window correction. The window input here is `Int64`.
