# Parsing shipment rows into CSV batches

The typed CSV reader appends one value per field. Giving the
compiler both [small helpers](../src/csv/batches.rt) at the call site
saves time across 600,000 fields. The batch size stays at 16,384 rows.

Each row reports the median and range of seven rounds of the
[same workload](workload.md). The reduction is relative to the
[previous revision](https://github.com/alexvresearch/rattle-dataframe/tree/e2a79d72ca3600a851271c7285c7ef576e17c441).

| Run | Before (ms) | After (ms) | pandas (ms) | Reduction |
| --- | ---: | ---: | ---: | ---: |
| First | 9.424 (9.310–9.779) | 7.922 (7.785–8.412) | 15.657 (15.312–16.328) | 15.9% |
| Repeat | 9.293 (9.219–9.587) | 7.932 (7.811–8.199) | 14.656 (14.272–15.270) | 14.6% |

The new build took less time in 14 of 14 paired rounds.

[Samples, checks and binary hashes](workload-csv.json) · [Driver](revisions.py)

The report reads 120,000 shipments, finds 23,959 late deliveries and
ranks 960 carrier and depot pairs. All six fields per group match
pandas 3.1.2 with its C parser. The timer covers reading the file,
filtering, grouping and ordering. It does not isolate parser speed.

A [batch regression](../tests/csv_batches.rt) checks both signed 64-bit
limits, quoted and unquoted empty fields, and the first out-of-range
value after a completed batch.

## Reproduction

Build `./run build-workload` in each checkout using the
[workload instructions](workload.md). From this checkout run
`python3 benches/revisions.py /path/to/before /path/to/after` with
the two executables and the same Python dependencies.

On 27 December 2026 we used translated x86-64 Linux containers on an
Apple M4 Pro with eight virtual CPUs. The driver discards a warmup
round, rotates program order and starts each round in a fresh process.
It checks that the two builds print identical results and compares
them against the reference. We ran the proofs separately from the
`-O3 --unproved` timing builds. Results apply to this workload and host.
