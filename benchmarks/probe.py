"""Read Parquet facts and retain an ordered left join with an in-memory dimension."""
from pathlib import Path
import time


MODES = ("probe_small", "probe_large", "probe_irregular", "probe_duplicate")
FILE = "facts.parquet"


def distinct(mode, rows):
    return {"probe_small": 16, "probe_large": rows, "probe_irregular": rows, "probe_duplicate": 4096}[mode]


def ranks(i, size):
    # Visit the full domain in each cycle. Rotate so the same keys do not always miss.
    stride = 1 if size % 104729 == 0 else 104729
    return (i * stride + (i // size) * 101 + 7) % size


def key(rank, size, mode):
    if mode == "probe_irregular":
        # Odd multiplier permutes the 40-bit domain. No collisions for these ranks.
        return (rank * 2685821657) % (1 << 40) - (1 << 39)
    return (2 * rank - size) * 1000003


def fixture(mode, rows, batch):
    import scan
    pa = scan.arrow()
    import numpy as np
    import pyarrow.parquet as pq

    size = distinct(mode, rows)
    extra = size // 8 if mode == "probe_duplicate" else 0
    i = np.arange(rows, dtype=np.int64)
    rank = ranks(i, size) + (i % 8 == 0) * size
    facts = pa.table(dict(id=key(rank, size, mode), x=i))
    pq.write_table(facts, FILE, row_group_size=min(batch, rows), compression="NONE",
                   use_dictionary=False, data_page_version="1.0")
    meta = pq.read_metadata(FILE)
    return dict(query="Read facts, build the dimension index and retain the ordered left join.",
                file=FILE, file_bytes=Path(FILE).stat().st_size, sha256=scan.digest(FILE),
                bytes_read=-1, format="Parquet, PLAIN Int64, uncompressed, V1 pages",
                keys="permuted 40-bit integers" if mode == "probe_irregular" else "regularly spaced integers",
                row_groups=meta.num_row_groups, left_rows=rows, right_rows=size + extra,
                right_distinct=size, duplicate_keys=extra, unmatched_facts=(rows + 7) // 8,
                validation="Check every key, fact position, dimension position and null. "
                           "Return weighted y, weighted x and matched output count.")


def reference(mode, rows, batch):
    """Compute exact output positions without reading the table or performing a join."""
    size = distinct(mode, rows)
    stride = 1 if size % 104729 == 0 else 104729
    count = right = left = matches = 0
    start = 7
    for i in range(rows):
        if i and i % size == 0:
            start += 101
        rank = (start + (i % size) * stride) % size
        count += 1
        left += count * (i + 1)
        if i % 8:
            matches += 1
            right += count * (size - rank)
            if mode == "probe_duplicate" and rank % 8 == 3:
                matches += 1
                count += 1
                left += count * (i + 1)
                right += count * (size + rank // 8 + 1)
    return count, right, [left, matches]


def reader(engine, mode, rows):
    """Prepare raw dimension columns only. Build the index within the returned query."""
    import numpy as np

    size = distinct(mode, rows)
    rank = np.arange(size - 1, -1, -1, dtype=np.int64)
    if mode == "probe_duplicate":
        rank = np.concatenate((rank, np.arange(3, size, 8, dtype=np.int64)))
    data = dict(id=key(rank, size, mode), y=np.arange(1, len(rank) + 1, dtype=np.int64))
    if engine == "pandas":
        import pandas as pd
        import pyarrow.parquet

        dim = pd.DataFrame(data)
        dim["y"] = pd.array(data["y"], dtype="Int64")

        def read():
            facts = pd.read_parquet(FILE, engine="pyarrow", use_threads=False)
            return facts.merge(dim, on="id", how="left", sort=False)
    else:
        import polars as pl

        dim = pl.DataFrame(data)

        def read():
            return (pl.scan_parquet(FILE, parallel="none")
                    .join(dim.lazy(), on="id", how="left", maintain_order="left_right").collect())
    return read


def validate(out, engine, mode, rows):
    """Check all output values in bounded slices after the timed query."""
    import numpy as np

    if list(out.columns) != ["id", "x", "y"]:
        raise ValueError(f"{mode} changed column order: {out.columns}")
    size = distinct(mode, rows)
    count = right = left = matches = 0
    for start in range(0, rows, 16384):
        x = np.arange(start, min(start + 16384, rows), dtype=np.int64)
        rank = ranks(x, size)
        missing = x % 8 == 0
        extra = (mode == "probe_duplicate") & ~missing & (rank % 8 == 3)
        # First match is from the reverse-ordered base, second from the appended rows.
        repeats = 1 + extra
        ids = np.repeat(key(rank + missing * size, size, mode), repeats)
        expected_x = np.repeat(x, repeats)
        expected_y = np.repeat(np.where(missing, 0, size - rank), repeats)
        if extra.any():
            second = 1 + np.flatnonzero(expected_x[1:] == expected_x[:-1])
            expected_y[second] = size + rank[extra] // 8 + 1

        part = out[count:count + len(expected_x)]
        values = part["y"]
        if engine == "pandas":
            nulls = values.isna().to_numpy()
            y = values.to_numpy(dtype=np.int64, na_value=0)
        else:
            nulls = values.is_null().to_numpy()
            y = values.fill_null(0).to_numpy()
        actual_x = part["x"].to_numpy()
        if not (np.array_equal(ids, part["id"].to_numpy()) and np.array_equal(expected_x, actual_x)
                and np.array_equal(expected_y, y) and np.array_equal(expected_y == 0, nulls)):
            raise ValueError(f"{mode} values or order changed in output slice starting at {count}")
        weights = np.arange(count + 1, count + len(y) + 1, dtype=np.int64)
        left += int(weights @ (actual_x + 1))
        right += int(weights @ y)
        matches += int((~nulls).sum())
        count += len(y)
    if count != len(out):
        raise ValueError(f"{mode} returned {len(out)} rows instead of {count}")
    return count, right, [left, matches]


def peer(engine, mode, rows, batch):
    read = reader(engine, mode, rows)
    start = time.perf_counter_ns()
    out = read()
    ns = time.perf_counter_ns() - start
    return (*validate(out, engine, mode, rows), ns)
