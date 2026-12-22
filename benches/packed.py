"""Read, gather, compute with and convert the same nullable Int64 values."""
from pathlib import Path
import time

FILE_MODES = ("packed_ipc", "packed_parquet")
MODES = (*FILE_MODES, "packed_access", "packed_expr", "packed_convert")
IPC = "packed.arrow"
PARQUET = "packed.parquet"
NULL_CODE = -1009
WORK = {
    "packed_ipc": "Materialize both IPC columns and sum non-null scores.",
    "packed_parquet": "Materialize both Parquet columns and sum non-null scores.",
    "packed_access": "Gather one nullable score per row with replacement and sum.",
    "packed_expr": "Materialize score + id with null propagation.",
    "packed_convert": "Round trip expanded nullable scores through packed Arrow storage.",
}


def fixture(mode, rows, batch):
    import scan
    pa = scan.arrow()
    import numpy as np
    import pyarrow.parquet as pq

    i = np.arange(rows, dtype=np.int64)
    score = pa.array(i * 37 % 2003 - 1001, mask=i % 13 == 0)
    table = pa.table({"id": i + 1, "score": score})
    # In-memory cases use a single contiguous batch loaded outside the timer.
    size = min(rows, batch) if mode in FILE_MODES else rows
    if mode == "packed_parquet":
        path = PARQUET
        pq.write_table(table, path, row_group_size=size, compression="NONE",
                       use_dictionary=False, data_page_version="1.0")
        encoding = "Parquet PLAIN, V1 pages, no compression"
    else:
        path = IPC
        with pa.ipc.new_file(path, table.schema) as writer:
            writer.write_table(table, max_chunksize=size)
        encoding = "Arrow IPC file V5, no compression"
    return dict(operation=WORK[mode], path=path, encoding=encoding, file_bytes=Path(path).stat().st_size,
                file_sha256=scan.digest(path), bytes_read=-1 if mode in FILE_MODES else 0,
                rows_per_batch=size, batches=(rows + size - 1) // size,
                schema=["id: Int64", "score: Int64"], null_scores=score.null_count,
                access_pattern="32-bit multiplicative hash, modulo row count" if mode == "packed_access" else None)


def reference(mode, rows, batch):
    """Independent scalar oracle. Nulls have their own code in the ordered check."""
    total = missing = weighted = 0
    for out in range(rows):
        i = out
        if mode == "packed_access":
            high = (2654435761 * out) % (1 << 32)
            i = (((high ^ (high >> 16)) * 1103515245) % (1 << 32)) % rows
        if i % 13 == 0:
            value = NULL_CODE
            missing += 1
        else:
            value = i * 37 % 2003 - 1001
            if mode == "packed_expr":
                value += i + 1
            total += value
        weighted += value * (out % 997 + 1)
    return rows, total, [missing, weighted]


def indices(i, rows):
    x = (i * 2654435761) & 0xffffffff
    return (((x ^ (x >> 16)) * 1103515245) & 0xffffffff) % rows


def expanded(pandas, score):
    """Return NumPy int64 values and an unpacked boolean null mask."""
    if pandas:
        return score.to_numpy(dtype="int64", na_value=0), score.isna()
    return score.fill_null(0).to_numpy(), score.is_null().to_numpy()


def prepare(engine, mode, rows):
    import scan
    import numpy as np

    pandas = engine == "pandas"
    if pandas:
        pa = scan.arrow()
        import pandas as pd
        import pyarrow.feather
        import pyarrow.parquet

        def read():
            if mode == "packed_parquet":
                return pd.read_parquet(PARQUET, engine="pyarrow", dtype_backend="pyarrow", use_threads=False)
            return pd.read_feather(IPC, dtype_backend="pyarrow", use_threads=False)

        def columns(frame):
            # Work on extension arrays to avoid creating or aligning a pandas index.
            return frame["id"].array, frame["score"].array
    elif engine == "polars":
        import polars as pl

        if pl.thread_pool_size() != 1:
            raise RuntimeError("expected one Polars worker")

        def read():
            if mode == "packed_parquet":
                return pl.read_parquet(PARQUET, parallel="none")
            return pl.read_ipc(IPC)

        def columns(frame):
            return frame["id"], frame["score"]
    else:
        raise ValueError(engine)

    if mode in FILE_MODES:
        def load():
            frame = read()
            score = frame["score"].array if pandas else frame["score"]
            return frame, score, score.sum()
        return load

    ids, score = columns(read())
    if mode == "packed_access":
        positions = indices(np.arange(rows, dtype=np.int64), rows)
        if not pandas:
            positions = pl.Series(positions, dtype=pl.UInt32)

        def gather():
            values = score.take(positions) if pandas else score.gather(positions)
            return None, values, values.sum()
        return gather
    if mode == "packed_expr":
        return lambda: (None, score + ids, None)
    if mode == "packed_convert":
        pa = scan.arrow()
        values, mask = expanded(pandas, score)

        def convert():
            # A contiguous NumPy value buffer can be shared. Validity must be repacked.
            array = pa.array(values, mask=mask)
            packed = pd.arrays.ArrowExtensionArray(array) if pandas else pl.from_arrow(array)
            return None, expanded(pandas, packed), None
        return convert
    raise ValueError(mode)


def checked(engine, mode, rows, output):
    """Validate every result and its null mask in bounded slices outside the timer."""
    import numpy as np

    frame, score, total = output
    pandas = engine == "pandas"
    if frame is not None and (len(frame) != rows or list(frame.columns) != ["id", "score"]):
        raise ValueError("input shape or field order changed")
    if mode == "packed_convert":
        if any(len(part) != rows for part in score):
            raise ValueError("conversion changed length")
    elif len(score) != rows:
        raise ValueError("result length changed")
    checksum = missing = weighted = 0
    for first in range(0, rows, 16384):
        end = min(rows, first + 16384)
        out = np.arange(first, end, dtype=np.int64)
        if frame is not None:
            ids = frame["id"][first:end].to_numpy()
            if not np.array_equal(ids, out + 1):
                raise ValueError(f"bad id starting at row {first}")
        if mode == "packed_convert":
            values, mask = (part[first:end] for part in score)
        else:
            values, mask = expanded(pandas, score[first:end])
        i = indices(out, rows) if mode == "packed_access" else out
        expected = i * 37 % 2003 - 1001
        if mode == "packed_expr":
            expected += i + 1
        if (values.dtype != np.int64 or mask.dtype != np.bool_
                or not np.array_equal(mask, i % 13 == 0)
                or not np.array_equal(values[~mask], expected[~mask])):
            raise ValueError(f"bad nullable Int64 data starting at row {first}")
        missing += int(mask.sum())
        checksum += int(values[~mask].sum())
        weighted += int(np.where(mask, NULL_CODE, values) @ (out % 997 + 1))
    if (mode in FILE_MODES or mode == "packed_access") and (total is None or int(total) != checksum):
        raise ValueError("sum disagrees with materialized values")
    return rows, checksum, [missing, weighted]


def peer(engine, mode, rows, batch):
    run = prepare(engine, mode, rows)
    start = time.perf_counter_ns()
    output = run()
    ns = time.perf_counter_ns() - start
    return (*checked(engine, mode, rows, output), ns)
