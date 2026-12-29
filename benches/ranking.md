# Stable sort and grouped ranks

Run from the repository root with the Docker runner on an idle machine.

```sh
./run benchmark --ranking --rows 100000 --rounds 7 > ranking-100k.json
```

The [driver](ranking.py) pins itself and its [Rattle child](ranking.rt) to
one logical Linux CPU. The runner compiles Rattle with `-O3` and uses the
versions in [requirements.txt](requirements.txt). On Arm hosts these
Linux x86-64 binaries run under translation, which can affect the engines
differently.

## Workload

Each input has three signed 64-bit columns. The row id records input order,
the team is drawn uniformly from 64 teams, and the score determines order.
Both engines start with the same rows in memory. The generator uses NumPy
seed 371.

| Input | Score distribution |
| --- | --- |
| Runs | Sort each consecutive block of 1,024 random scores ascending, including the last short block. |
| Random | Draw scores uniformly from −65,536 through 65,535. Runs use these same scores. |
| Ties | Draw scores uniformly from −4 through 3. |

The sort returns **all three columns**, ascending by score. Equal scores
keep their input order. Each rank query independently groups by team and
returns one rank per input row in original order.

| Query | Rattle `RecordBatch` | pandas | Example ranks for 2, 2, 7 |
| --- | --- | --- | --- |
| sort | `sort_by("score")` | `sort_values` with stable ordering and a fresh index | |
| min | `group_min_rank("team", "score")` | grouped rank with `method="min"` | 1, 1, 3 |
| dense | `group_dense_rank("team", "score")` | grouped rank with `method="dense"` | 1, 1, 2 |
| average | `group_average_rank("team", "score")` | grouped rank with `method="average"` | 1.5, 1.5, 3 |

## Checks and timing

Before measuring, both engines process a ten-row case with missing
teams, missing scores, ties and a singleton team. Missing teams form one
group. Missing scores sort first and tie for the first positions in their
group. Only this small case contains nulls. The file reserves −2,147,483,648
for missing cells and the reader converts it before querying.

For every result, including warmups, Python checks all sorted rows against
ordering by score and original position. It computes expected ranks from
per-team score frequencies and compares every position exactly. The
minimum and dense rank comparisons accept pandas floating-point values
equal to the integer ranks. Any discrepancy aborts the report.

Two warmup rounds precede seven timed rounds per query and input. Both
engines run each round, alternating which goes first. Each clock covers
one eager public operation through result construction, including grouping
for ranks. Input generation, process startup, serialization, transfer and
validation are outside the clocks. The JSON contains raw nanoseconds,
medians, minima, maxima and input and reference output hashes. The default
run checks 224 results including eight from the nullable case.

These measurements cover in-memory operations on a narrow table. They
exclude file ingestion and downstream analysis. A difference smaller than
run-to-run variation is inconclusive.

## Local comparison, 29 December 2026

On 100,000 rows, pandas had the lower median for all four operations on
partly sorted runs. Rattle had the lower median on random keys and on
heavy ties. For example, sorting runs took 5.27 ms in Rattle and 3.48 ms
in pandas. That ordering reversed for random keys. The minimum rank
ranges overlap for runs, so the size of that difference is uncertain.

Each cell gives the median in milliseconds followed by the observed range
across seven trials. Both engines produced the expected values in all
224 timed and untimed checks combined.

| Scores | Operation | Rattle (ms) | pandas (ms) |
| --- | --- | ---: | ---: |
| Runs | sort | 5.272 (5.216–5.382) | 3.475 (3.304–3.797) |
| Runs | min rank | 8.823 (8.520–9.310) | 8.162 (8.079–8.622) |
| Runs | dense rank | 8.844 (8.656–8.985) | 8.310 (8.177–8.457) |
| Runs | average rank | 9.222 (8.717–9.304) | 8.242 (7.986–8.549) |
| Random | sort | 5.245 (5.084–5.662) | 6.476 (5.849–6.991) |
| Random | min rank | 9.120 (8.633–9.444) | 10.255 (9.872–10.586) |
| Random | dense rank | 9.053 (8.562–9.212) | 10.300 (9.985–10.628) |
| Random | average rank | 9.365 (8.853–10.032) | 10.666 (10.257–10.965) |
| Ties | sort | 1.874 (1.838–2.044) | 2.676 (2.511–3.102) |
| Ties | min rank | 2.841 (2.568–2.978) | 6.504 (6.000–6.964) |
| Ties | dense rank | 2.767 (2.548–2.933) | 6.481 (5.992–6.626) |
| Ties | average rank | 2.996 (2.754–3.229) | 6.456 (6.077–6.608) |

The [raw results](ranking-100k.json) came from an Apple M4 Pro running
Linux x86-64 in Docker under translation. Both engines used the same
logical CPU. The machine had other work outside the benchmark. This
comparison used the [library at 246527a](https://github.com/alexvresearch/rattle-dataframe/tree/246527a6410ec9cba5aaa3fea46177617a461635)
with the benchmark added locally, Python 3.12.16, NumPy 2.5.5 and pandas
3.1.2. The raw revision field is empty because the driver was new.
It includes hashes of the driver, executable, inputs and expected outputs.
The timings describe this workload and host. They do not isolate why the
cost changes with key order or predict performance on native hardware.
