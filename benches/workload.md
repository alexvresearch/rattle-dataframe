# Late shipment report

[Latest comparison · Parsing shipment rows into CSV batches](workload-csv.md)

Which carrier and depot pairs delivered the most shipments over an hour late?
The input is a synthetic CSV export of 120,000 completed shipments. Each row
has two numeric IDs, promised and actual transit times in minutes and a freight
charge in cents. The generator uses seed 4319, 12 carriers and 80 depots.
Eight hubs receive about half the volume. Roughly one shipment in five misses
its promise by more than 60 minutes.

Both implementations open and parse the same file, subtract promised time from
actual time and keep delays strictly above 60 minutes. They group by carrier
and depot and compute the number of late shipments, total and maximum minutes
late and total freight charged on those shipments. The report ranks groups by
decreasing count, breaking ties by increasing carrier ID then depot ID.

Rattle uses a typed CSV scan with 16,384 rows per batch and a grouped reduction.
The pandas comparison uses its C CSV reader with explicit int64 columns and
missing-value detection disabled because the export has no missing fields.
It materializes the full input, uses vectorized arithmetic and named group
aggregations, and skips sorting group keys before the final ranking.

The timer measures nanoseconds from file open through materialization of the
ordered report, after one complete warm-up. Fixture generation, imports, JSON
serialization and verification are excluded. All six integer fields of every
ranked row must match exactly. The warm run measures cached file access and
processing of clean numeric data. It does not measure cold storage, missing
data handling, text-heavy exports or memory usage.

## Local measurements

| Implementation | Median (ms) | Min–max (ms) |
| --- | ---: | ---: |
| Rattle | 9.377 | 9.165–9.551 |
| pandas 3.1.2 | 14.983 | 14.178–16.006 |

All 960 groups matched, covering 23,959 late shipments.

[All seven pairs and source hashes](workload.json) · [Rattle program](workload.rt) · [Reference and checks](workload.py) · [Timing driver](measure.py)

Measured on 27 December 2026 using [library revision e3d688d](https://github.com/alexvresearch/rattle-dataframe/tree/e3d688dbe68361468465da77cfd4bb7b38ad3a07).
An Apple M4 Pro ran Linux x86-64 containers under translation in an eight-vCPU
ARM Linux VM. These timings describe this workload and environment. Native
hardware, other inputs and different compiler settings can change the result.

The driver checks a preliminary pair and rejects missing, extra and malformed
output. It then runs seven pairs in fresh processes with one warm-up per side,
alternating which side goes first. Every pair must pass the output checks.
The library proof build ran separately. The timed program uses `-O3` and
`--unproved`. The timing harness and comparison are runtime checks.

## Reproduce the comparison

Use a Linux x86-64 environment with Python 3.12 and the repository’s usual build prerequisites. From the repository root run

```sh
set -e
mkdir -p .work/bench
python3.12 -m venv .work/bench/venv
.work/bench/venv/bin/python -m pip install pandas==3.1.2 numpy==2.5.5
./run build-workload > .work/bench/workload
chmod +x .work/bench/workload
.work/bench/venv/bin/python -B benches/measure.py .work/bench/workload
```

Append `--smoke` to the last command for a single correctness check.
