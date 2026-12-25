# Choosing an API for a million rows

[All measurements](README.md) · [Slower medians](pandas.md) · [Public datasets](fieldwork.md)

With matching sorted keys, a join that borrowed its output took **0.837 ms**.
An independent copy took **10.400 ms**. Which result the caller needs
matters more here than the improvement to key comparison.

## Release 0.3.0

[Revision 9f1e3e1](https://github.com/alexvresearch/rattle-dataframe/tree/9f1e3e147cafdb239cf86d8bd608dab5c3e4303e)
has the code of 0.3.0. The first column is the earlier Rattle median from the
comparison further down. Both peers ran again with the new revision. All
values are milliseconds.

### 1,024 possible keys in 0.3.0

[Raw samples](paths-9f1e3e1-rows.json)

| Path | 41cd03d | 0.3.0 (range) | pandas | Polars |
| --- | ---: | ---: | ---: | ---: |
| Fused filter and projection | 1.295 | 0.601 (0.503–0.693) | 2.702 | 1.795 |
| Eager filter and projection | 3.583 | 2.959 (2.895–3.108) | 2.702 | 1.795 |
| Lazy filter and projection | 3.354 | 2.852 (2.774–3.159) | 2.702 | 1.795 |
| Integer sum | 1.310 | 1.335 (1.300–1.436) | 8.712 | 4.917 |
| Generic sum | 8.753 | 8.481 (8.165–8.843) | 8.712 | 4.917 |
| CSV to integer sum | 20.023 | 19.498 (18.897–19.888) | 39.186 | 29.110 |

### 1,000,000 possible keys in 0.3.0

[Raw samples](paths-9f1e3e1-groups.json)

| Path | 41cd03d | 0.3.0 (range) | pandas | Polars |
| --- | ---: | ---: | ---: | ---: |
| Fused filter and projection | 1.179 | 0.524 (0.513–0.544) | 2.713 | 1.762 |
| Eager filter and projection | 3.618 | 3.026 (2.933–3.081) | 2.713 | 1.762 |
| Lazy filter and projection | 3.347 | 2.868 (2.833–2.932) | 2.713 | 1.762 |
| Integer sum | 35.681 | 26.439 (25.529–28.740) | 46.413 | 46.762 |
| Generic sum | 82.988 | 80.852 (80.235–82.240) | 46.413 | 46.762 |
| CSV to integer sum | 57.621 | 47.514 (46.467–48.946) | 84.351 | 75.409 |

### Joins, columns and files in 0.3.0

[Joins and columns](paths-9f1e3e1-series.json) · [Files](paths-9f1e3e1-scan.json)

| Path | 41cd03d | 0.3.0 (range) | pandas | Polars |
| --- | ---: | ---: | ---: | ---: |
| Join, copy output | 10.400 | 10.196 (10.160–10.309) | 2.892 | 75.933 |
| Join, consume inputs | 0.898 | 1.705 (1.635–1.736) | 2.892 | 75.933 |
| Join, borrow output | 0.837 | 1.712 (1.609–1.735) | 2.892 | 75.933 |
| Add, packed | 1.530 | 1.323 (1.281–1.354) | 2.961 | 0.283 |
| Add, expanded | 3.297 | 3.288 (3.247–3.373) | 2.961 | 0.283 |
| Convert, fresh output | 3.860 | 3.854 (3.821–3.993) | 3.223 | 2.904 |
| Convert, reuse output | 1.296 | 1.379 (1.355–1.390) | 3.223 | 2.904 |
| IPC file, packed | 5.134 | 4.247 (4.106–4.422) | 4.738 | 5.487 |
| IPC file, visit | 4.079 | 3.194 (2.954–3.302) | 4.738 | 5.487 |
| Parquet, packed | 6.964 | 7.589 (7.407–7.705) | 10.402 | 10.149 |
| Parquet, visit | 5.198 | 4.361 (4.244–5.133) | 10.402 | 10.149 |
| CSV, full | 21.121 | 16.254 (16.102–16.285) | 34.680 | 27.109 |
| CSV, visit | 23.619 | 19.321 (19.158–19.920) | 34.680 | 27.109 |
| IPC stream, full | 9.074 | 7.950 (7.849–8.145) | 5.028 | 3.566 |
| IPC stream, visit | 3.936 | 3.450 (3.092–3.672) | 5.028 | 3.566 |
| Parquet, full | 9.414 | 8.377 (8.044–8.534) | 8.984 | 6.981 |
| Parquet, visit | 4.699 | 3.099 (3.062–3.454) | 8.984 | 6.981 |

The fused filter takes half the time it did. Joins on keys that already line
up take about twice as long as at 41cd03d. That is unchanged since 0.2.0. The
[changelog](../CHANGELOG.md) lists what got slower since 0.2.0.

## The earlier comparison

We compared [3081b4b](https://github.com/alexvresearch/rattle-dataframe/tree/3081b4b1da822c9abdb5ad9b323bc7ed1897f24d)
and [41cd03d](https://github.com/alexvresearch/rattle-dataframe/tree/41cd03df87edbdbcca35bf173fc0b0a9dc4362f8).
Each table shows **median repeat milliseconds**. Change is relative to
the earlier Rattle median. A negative change means less time. The
parentheses give the minimum and maximum for the later Rattle run.
Both peers ran again with that revision. “Overlap” means the Rattle
and pandas sample ranges intersected. It is a descriptive check only.

Across the four later runs, [the audit](audit.py) found **13 Rattle
medians higher than pandas**, including five with overlapping ranges.
The count includes separate workloads for the two key distributions.
The tables cover every slower path plus related alternatives. The raw
files also include controls, first-call data where available and checks.

The scan and series drivers also record first calls and peak process
memory. In those two runs, fresh column conversion was the only higher
first-call median against pandas (5.586 vs 3.906 ms). No measured Rattle
path had a higher median peak process size than pandas. These peaks
include process startup, inputs and imported libraries. The two
filtering and grouping runs report repeat timings only.

## Filters and grouping

- `filter_select` evaluates the predicate and writes only the projected
  values. Eager `filter` clones retained rows before `select` runs.
  The lazy iterator avoids that intermediate table, but its output size
  is unknown until collection. All three preserve input order.
- `group_sum_i64` uses a specialized integer index. Generic `group_sum`
  supports any ordered key and maintains an ordered map. Its cost
  increases as the number of distinct keys grows. The key counts below
  are the sizes of the sampling domains.

### 1,024 possible keys

[Before](paths-3081b4b-rows.json) · [After](paths-41cd03d-rows.json)

| Path | Before | After (range) | Change | pandas | Polars | Slower than pandas |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Fused filter and projection | 1.295 | 1.295 (1.127–1.414) | +0.0% | 2.872 | 1.909 | no |
| Eager filter and projection | 3.634 | 3.583 (3.410–3.753) | -1.4% | 2.872 | 1.909 | yes |
| Lazy filter and projection | 3.353 | 3.354 (3.116–3.532) | +0.0% | 2.872 | 1.909 | yes, overlap |
| Integer sum | 1.329 | 1.310 (1.243–1.393) | -1.4% | 9.177 | 5.312 | no |
| Generic sum | 8.878 | 8.753 (8.393–9.263) | -1.4% | 9.177 | 5.312 | no, overlap |

### 1,000,000 possible keys

[Before](paths-3081b4b-groups.json) · [After](paths-41cd03d-groups.json)

| Path | Before | After (range) | Change | pandas | Polars | Slower than pandas |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Fused filter and projection | 1.174 | 1.179 (1.139–1.356) | +0.4% | 2.947 | 1.979 | no |
| Eager filter and projection | 3.640 | 3.618 (3.445–4.032) | -0.6% | 2.947 | 1.979 | yes |
| Lazy filter and projection | 3.433 | 3.347 (3.181–3.726) | -2.5% | 2.947 | 1.979 | yes, overlap |
| Integer sum | 36.854 | 35.681 (34.012–38.263) | -3.2% | 48.344 | 48.035 | no |
| Generic sum | 83.756 | 82.988 (82.103–94.235) | -0.9% | 48.344 | 48.035 | yes |

## Dense joins and nullable columns

- `join_view_on` borrows aligned input columns. `into_join_on` takes
  ownership and can move them. `join_on` leaves the inputs available
  and copies three million nullable integers into independent storage,
  about 46 MiB in this build. The copy median rose 2.1% with overlapping
  before and after ranges. Checking aligned keys by value helped the
  other two paths.
- Conversion packs and unpacks one column. Processing eight words per
  validity byte reduced fresh conversion time by 15.2%. Reusing the
  output with `unpack_into` reduced it by 36.8%. The pandas conversion
  can share contiguous NumPy values. Rattle's expanded values store
  a separate optional value at every position.
- Expanded addition now selects the arithmetic operation once per
  column pair. It still checks overflow in row order. Packed addition
  operates directly on fixed-width bytes and a validity bitmap.

[Before](paths-3081b4b-series.json) · [After](paths-41cd03d-series.json)

| Path | Before | After (range) | Change | pandas | Polars | Slower than pandas |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Join, copy output | 10.187 | 10.400 (10.246–10.576) | +2.1% | 3.067 | 83.791 | yes |
| Join, consume inputs | 1.379 | 0.898 (0.836–0.934) | -34.9% | 3.067 | 83.791 | no |
| Join, borrow output | 1.376 | 0.837 (0.824–0.847) | -39.2% | 3.067 | 83.791 | no |
| Add, packed | 1.596 | 1.530 (1.517–1.577) | -4.1% | 2.990 | 0.339 | no |
| Add, expanded | 3.905 | 3.297 (3.184–3.546) | -15.6% | 2.990 | 0.339 | yes, overlap |
| Convert, fresh output | 4.553 | 3.860 (3.724–3.993) | -15.2% | 3.249 | 2.939 | yes |
| Convert, reuse output | 2.050 | 1.296 (1.260–1.312) | -36.8% | 3.249 | 2.939 | no |
| IPC file, packed | 5.051 | 5.134 (4.573–5.488) | +1.7% | 5.086 | 6.597 | yes, overlap |
| IPC file, expanded | 8.787 | 9.023 (8.367–9.809) | +2.7% | 5.086 | 6.597 | yes |
| IPC file, reuse | 3.630 | 3.474 (2.941–3.704) | -4.3% | 5.086 | 6.597 | no |
| IPC file, visit | 4.124 | 4.079 (3.468–4.538) | -1.1% | 5.086 | 6.597 | no |
| Parquet, packed | 8.173 | 6.964 (6.645–7.251) | -14.8% | 10.794 | 10.395 | no |
| Parquet, expanded | 10.198 | 9.976 (9.746–10.494) | -2.2% | 10.794 | 10.395 | no, overlap |
| Parquet, visit | 5.602 | 5.198 (4.729–5.611) | -7.2% | 10.794 | 10.395 | no |

## Complete file reads and sums

Visitors discard batches after summing. Full reads and `Scan` collection
retain expanded columns through the final timestamp. The integer IPC
reader retains values and validity buffers. The [scan driver](scan.rt)
checks both columns row by row after the timed repeat for full and
collected IPC and Parquet results. Its visitors check count and sum.

The full IPC read took 5.0% longer than before. The Parquet visitor
took 15.2% longer, though its median remained below both peers.
The complete runs used separate processes at different times. Changes
in these controls cannot be attributed to a particular optimization.

[Before](paths-3081b4b-scan.json) · [After](paths-41cd03d-scan.json)

| Path | Before | After (range) | Change | pandas | Polars | Slower than pandas |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| IPC stream, full | 8.640 | 9.074 (8.749–9.750) | +5.0% | 5.473 | 4.003 | yes |
| IPC stream, collect | 8.415 | 8.405 (7.956–8.892) | -0.1% | 5.473 | 4.003 | yes |
| IPC stream, visit | 4.277 | 3.936 (3.365–4.396) | -8.0% | 5.473 | 4.003 | no |
| IPC stream, integer | 4.777 | 5.138 (4.040–5.343) | +7.5% | 5.473 | 4.003 | no, overlap |
| Parquet, full | 9.109 | 9.414 (8.779–10.341) | +3.4% | 9.426 | 8.625 | no, overlap |
| Parquet, collect | 8.680 | 9.532 (8.331–10.111) | +9.8% | 9.426 | 8.625 | yes, overlap |
| Parquet, visit | 4.078 | 4.699 (3.688–5.109) | +15.2% | 9.426 | 8.625 | no |

## Reproduce

The runs used one logical CPU in Linux x86-64 Docker under Rosetta
on an Apple M4 Pro, Rattle `-O3`, pandas 3.1.2, Polars 2.2.0, PyArrow
27.0.0 and NumPy 2.5.5. File inputs were warm. The baseline checkout
was `634345e` with the two scan driver files from `3081b4b`. This
matches the `3081b4b` tree. Its raw revision field is null because
the driver detected local changes. Both runs used the same timing
boundaries. See [file scans](scan.md) and [compact operations](indices.md)
for layout and validation details.

Run at each linked revision, saving the JSON outside the source tree.

```sh
./run benchmark --sizes 1000000 --keys 1024 --threshold 0 --rounds 15
./run benchmark --sizes 1000000 --keys 1000000 --threshold 0 --rounds 12
./run benchmark --series --rows 1000000 --batch 16384 --rounds 5 \
  --cases joins_dense packed_ipc packed_expr packed_convert packed_parquet
./run benchmark --scan --rows 1000000 --batch 16384 --rounds 5
```

Run `python3 benches/audit.py benches/paths-41cd03d-*.json`
to list the later comparisons with higher repeat medians than pandas.
