# Share a margin across a grouped report

From the repository root, use Docker with Linux amd64 support and CPU 0
available. Cache both pinned images first. The measurement runs offline.

```sh
. ./toolchain.sh
docker pull --platform linux/amd64 "$image"
docker pull --platform linux/amd64 python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
sh benches/margin/run.sh > samples.json
```

Four 250,000-row batches hold nullable sales and costs. Keep positive
margins and rows with missing sales. Group by margin and return its sum,
count of known values and group size in first-seen order. Each process
checks the output schema and a separate zero limit. Python checks every
row against an independent calculation. All 101 groups must match,
including a null key with null sum and zero known values.

| Plan | Margin evaluations per visited batch | Columns before filtering | Filter |
| --- | ---: | ---: | --- |
| direct | 4, for key, sum, count and predicate | 5 | Borrowed |
| named | 1 | 3 | Borrowed |
| reuse | 1 via `GroupReport::aggregate_expr_batches` | 3 | Consuming |

The full run retains 584,429 rows. The 200,003-row cap cuts the second
filtered batch. Each plan processes one projected batch at a time.
All input batches are resident when timing starts.

Read `budgets.all` and `budgets.cap` in the JSON. Each has ten rounds of
three fresh processes, rotating and reversing the order. Positive paired
differences favor the second plan. Compare direct with named to isolate
sharing with borrowed filtering. Direct versus reuse also includes the
change to consuming the projection.

Timing includes plan creation through report completion and input disposal.
It excludes fixture creation and validation. Linux VmHWM includes input,
allocator and process memory. Growth is the increase over the pre-query
high-water mark. It cannot isolate temporary allocations. The capped plan
can allocate a prefix slice. Record CPU and emulation when comparing runs.
This is an optimized runtime build without proof checking.

## One measurement

On 30 December 2026, a development build ran on an Apple M4 Pro with
Rosetta translating Linux amd64. These are medians over ten runs per
plan, with one CPU and a 1,800 MiB container limit.

| Plan | Full ms | Full peak KiB | Capped ms | Capped peak KiB |
| --- | ---: | ---: | ---: | ---: |
| direct | 36.09 | 79,244 | 22.80 | 84,748 |
| named | 25.72 | 65,432 | 16.26 | 69,288 |
| reuse | 23.10 | 58,584 | 14.64 | 62,452 |

The shared report used less peak memory than direct in all 20 pairs.
The borrowed named plan beat the shared report on elapsed time in one
full round. These comparisons cover this distribution and machine only.
