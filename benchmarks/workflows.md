# Top-k selection and Parquet projection

[All benchmarks](README.md) · [API reference](../API.md) · [Roadmap](../ROADMAP.md)

On a million rows, projecting two Parquet columns and keeping the highest
100 scores took **7.877 ms** in Rattle. Reading all eight columns and using
a full stable sort took **63.159 ms**. The projected read alone took
4.205 ms in Rattle, 3.188 ms in pandas and 1.960 ms in Polars.

Times are **median milliseconds (minimum–maximum)** across 12 measured
runs per method. Lower is faster. The change column compares Rattle's two
workflows in the same optimized binary. This isolates the choice of API
from changes to the compiler or library build.

### One million rows

[Raw samples](workflows-1m.json) · 64,032,594 bytes of Parquet input

| Query | Rattle baseline | Rattle new | Time change | pandas | Polars |
| --- | ---: | ---: | ---: | ---: | ---: |
| Top 100 in memory | 27.586 (27.144–27.969) | 0.535 (0.490–0.648) | −98.1% | 6.859 (6.381–7.974) | 14.181 (13.633–19.300) |
| Read 2 of 8 columns | 33.733 (32.634–36.398) | 4.205 (4.176–4.433) | −87.5% | 3.188 (2.990–4.723) | 1.960 (1.617–5.207) |
| Parquet to top 100 | 63.159 (61.588–65.586) | 7.877 (7.748–8.014) | −87.5% | 9.933 (9.359–13.412) | 17.380 (14.423–23.304) |

### One hundred thousand rows

[Raw samples](workflows-100k.json) · 6,404,857 bytes of Parquet input

| Query | Rattle baseline | Rattle new | Time change | pandas | Polars |
| --- | ---: | ---: | ---: | ---: | ---: |
| Top 100 in memory | 2.147 (2.074–2.186) | 0.059 (0.054–0.070) | −97.3% | 1.071 (0.907–2.153) | 0.968 (0.895–1.217) |
| Read 2 of 8 columns | 1.691 (1.604–1.718) | 0.392 (0.385–0.421) | −76.8% | 1.423 (1.261–1.679) | 0.849 (0.705–1.230) |
| Parquet to top 100 | 4.045 (3.930–4.085) | 0.743 (0.717–0.784) | −81.6% | 2.648 (2.119–3.122) | 1.900 (1.534–2.564) |

## What the clock includes

All inputs are in memory. Each row has an increasing ID and a signed
64-bit score. The generator forces a tie at the cutoff. The required
order is descending score, then ascending input position. Every method
must produce the same 100 IDs and scores in that order.

- **Top 100 in memory.** The baseline copies the input so it can call
  the consuming stable sort and retain the first 100 rows. The new
  `top_k_by` keeps a heap of at most 100 candidates. It copies the selected
  pairs into an owned result. pandas uses `nlargest` with first-occurrence
  ties. Polars uses `top_k` on score and ID, then sorts the selected rows
  because [Polars does not guarantee output order](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.top_k.html).
- **Read 2 of 8 columns.** A single uncompressed Parquet row group contains
  eight nullable Int64 fields, all populated, with PLAIN values on V1
  pages. The baseline calls `read_file` then `RecordBatch::project`. The
  new reader calls `read_columns` and leaves six columns undecoded.
  pandas uses PyArrow and Polars uses its native reader. Both receive
  the requested column names. Each method materializes the two columns.
- **Parquet to top 100.** The baseline decodes every column and builds
  rows directly from the ID and score slices before the full sort.
  The new path reads just those columns and applies bounded selection.
  Both Rattle times include the conversion to typed rows. Each Python
  method runs its projected read followed by its top-100 query.

The smaller heap avoids ordering the rest of the table. For the million-row
combined query, the separate projected read alone took about 53% of the
combined median. That ratio compares separately timed runs. Disk access,
other compression codecs, missing values, a different limit or many row
groups can change the balance.

## Reproduce locally

Run from the repository root at [revision 0099e9d](https://github.com/alexvresearch/rattle-dataframe/tree/0099e9d41b9423b55a6e2d735e9980df5eb61906).

```sh
./run benchmark --workflows --rows 100000 --rounds 12
./run benchmark --workflows --rows 1000000 --rounds 12
```

The [driver](workflows.py) rotates the four methods each round. It
discards two warmups per method and checks every result against the input
pairs or an independent Python heap selection. Across both sizes, 336
queries passed including warmups. Timers exclude input generation,
process startup, validation and result transfer. The [Rattle queries](workflows.rt)
compile with `-O3`.

These measurements use Linux x86-64 Docker under Rosetta on an Apple M4 Pro
with affinity restricted to one logical CPU. Python 3.12.16, pandas 3.1.2,
Polars 2.2.0, NumPy 2.5.5 and PyArrow 27.0.0 ran with single-threaded
worker pools. Native and multicore performance may differ. The raw files
include versions, input hashes, timings and the exact revision.
