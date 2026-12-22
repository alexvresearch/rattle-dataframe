"""Project two nullable Int64 fields from an ordered list of evolving Parquet files."""
from pathlib import Path
import time

# Vary file count and physical width separately.
SHAPES = {"aligned_few": (4, 1), "aligned_many": (32, 1), "aligned_wide": (4, 12)}
MODES = tuple(SHAPES)
OUTPUT = ["id", "score"]
NULL_CODE = -1013  # Outside the range of any generated score.


def layout(mode, rows):
    count, extra = SHAPES[mode]
    paths = [f"{mode}-{part:03}.parquet" for part in range(min(count, rows))]
    return paths, OUTPUT + [f"extra_{i}" for i in range(extra)]


def fixture(mode, rows, batch):
    import scan
    pa = scan.arrow()
    import numpy as np
    import pyarrow.parquet as pq

    paths, schema = layout(mode, rows)
    files = []
    for part, path in enumerate(paths):
        first = rows * part // len(paths)
        stop = rows * (part + 1) // len(paths)
        i = np.arange(first, stop, dtype=np.int64)
        values = {"id": i + 1}
        if part % 4 != 2:
            values["score"] = pa.array((i * 37 + 11) % 2003 - 1001, mask=i % 29 == 0)
        for k, name in enumerate(schema[2:]):
            values[name] = (i * (k + 3) + k) % 8191
        names = list(values)
        if part % 4 == 1:
            names.reverse()
        elif part % 4:
            names.insert(0, names.pop())
        table = pa.table({name: values[name] for name in names})
        pq.write_table(table, path, row_group_size=min(rows, batch), compression="NONE",
                       use_dictionary=False, data_page_version="1.0")
        meta = pq.read_metadata(path)
        selected = [names.index(name) for name in OUTPUT if name in names]
        projected = sum(meta.row_group(j).column(k).total_compressed_size
                        for j in range(meta.num_row_groups) for k in selected)
        files.append(dict(path=path, columns=names, rows=meta.num_rows, row_groups=meta.num_row_groups,
                          file_bytes=Path(path).stat().st_size, projected_chunk_bytes=projected,
                          sha256=scan.digest(path)))
    return dict(files=files, file_count=len(files), schema=schema, projection=OUTPUT,
                file_bytes=sum(f["file_bytes"] for f in files),
                projected_chunk_bytes=sum(f["projected_chunk_bytes"] for f in files),
                row_groups=sum(f["row_groups"] for f in files), bytes_read=-1,
                format="Parquet, PLAIN Int64, uncompressed, V1 pages",
                nulls="score absent in files 2 mod 4 and null at zero-based rows divisible by 29")


def reference(mode, rows, batch):
    """Row-wise oracle independent of Arrow, DataFrame APIs and fixture files."""
    files = min(rows, SHAPES[mode][0])
    checksum = total = valid = ids = 0
    for row in range(rows):
        part = ((row + 1) * files - 1) // rows
        weight = row % 997 + 1
        ids += (row + 1) * weight
        if part % 4 == 2 or row % 29 == 0:
            score = NULL_CODE
        else:
            score = (row * 37 + 11) % 2003 - 1001
            total += score
            valid += 1
        checksum += score * weight
    return rows, checksum, [total, valid, ids]


def checked(frame, pandas, rows, files):
    """Check every id, score, null and column position in bounded slices after timing."""
    import numpy as np

    if len(frame) != rows or list(frame.columns) != OUTPUT:
        raise ValueError("projected frame shape or column order changed")
    checksum = total = valid = ids = 0
    for start in range(0, rows, 16384):
        end = min(start + 16384, rows)
        i = np.arange(start, end, dtype=np.int64)
        part = ((i + 1) * files - 1) // rows
        nulls = (part % 4 == 2) | (i % 29 == 0)
        expected = np.where(nulls, NULL_CODE, (i * 37 + 11) % 2003 - 1001)
        piece = frame.iloc[start:end] if pandas else frame.slice(start, end - start)
        keys = piece["id"].to_numpy()
        score = piece["score"]
        if pandas:
            missing = score.isna().to_numpy()
            values = score.to_numpy(dtype=np.int64, na_value=NULL_CODE)
        else:
            missing = score.is_null().to_numpy()
            values = score.fill_null(NULL_CODE).to_numpy()
        if not (np.array_equal(keys, i + 1) and np.array_equal(missing, nulls)
                and np.array_equal(values, expected)):
            raise ValueError(f"aligned values or row order changed in [{start}, {end})")
        weights = 1 + i % 997
        checksum += int(values @ weights)
        ids += int(keys @ weights)
        valid += int((~missing).sum())
        total += int(values[~missing].sum())
    return rows, checksum, [total, valid, ids]


def reader(engine, paths, names):
    if engine == "pandas":
        import scan
        pa = scan.arrow()
        import pandas as pd
        import pyarrow.parquet

        schema = pa.schema([(name, pa.int64()) for name in names])

        def read():
            return pd.read_parquet(paths, columns=OUTPUT, schema=schema, engine="pyarrow",
                                   use_threads=False, dtype_backend="pyarrow")

        return read, pd.ArrowDtype(pa.int64())
    if engine == "polars":
        import polars as pl

        if pl.thread_pool_size() != 1:
            raise RuntimeError("expected one Polars worker")
        schema = {name: pl.Int64 for name in names}

        def read():
            return (pl.scan_parquet(paths, schema=schema, missing_columns="insert", parallel="none")
                    .select(OUTPUT).collect())

        return read, pl.Int64
    raise ValueError(engine)


def peer(engine, mode, rows, batch):
    paths, names = layout(mode, rows)
    read, dtype = reader(engine, paths, names)
    start = time.perf_counter_ns()
    frame = read()
    ns = time.perf_counter_ns() - start
    if list(frame.dtypes) != [dtype, dtype]:
        raise ValueError(f"expected {engine} Int64 output")
    return (*checked(frame, engine == "pandas", rows, len(paths)), ns)
