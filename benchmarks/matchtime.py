"""Grouped as-of joins on two layouts of the same observations."""
import time

MODES = ("matchtime_grouped_backward", "matchtime_grouped_nearest",
         "matchtime_interleaved_backward", "matchtime_interleaved_nearest")
SITES = 64
TOLERANCE = 4


def fixture(mode, rows, batch):
    grouped = mode.startswith("matchtime_grouped_")
    return dict(
        bytes_read=0, left_rows=rows, right_rows=rows, sites=min(rows, SITES),
        query="As-of join by site on Int64 ts, preserve every left row and its order.",
        strategy=mode.rsplit("_", 1)[1], tolerance=TOLERANCE,
        layout="Contiguous sites, sorted within each site." if grouped else
               "Round-robin sites, globally time-ordered on each side.",
        ordering="pandas sorts both inputs by time and restores left order inside the timer."
                 if grouped else "No sorting needed.",
        ticks="Right tick 11*k-7 at site observation k. Left offset 5*k%7 + 9*site//64 - 7. "
              "Odd right spacing precludes nearest ties.",
        validation="All left keys, ticks, payloads and nullable right matches in order. "
                   "Weighted y, weighted x and match count.")


def reference(mode, rows, batch):
    """Enumerate eligible neighbors using the spacing of the input grid."""
    grouped = mode.startswith("matchtime_grouped_")
    nearest = mode.endswith("_nearest")
    order = (j for site in range(SITES) for j in range(site, rows, SITES)) if grouped else range(rows)
    weighted = left = hits = 0
    for pos, j in enumerate(order, start=1):
        k, site = divmod(j, SITES)
        offset = k * 5 % 7 + site * 9 // SITES - 7
        left += pos * pos
        # The tolerance neighborhoods are disjoint; at most one can qualify.
        for step in (-1, 0, 1):
            distance = offset - 11 * step
            candidate = j + step * SITES
            if (0 <= candidate < rows and abs(distance) <= TOLERANCE
                    and (nearest or distance >= 0)):
                weighted += pos * (candidate + 1)
                hits += 1
                break
    return rows, weighted, [left, hits]


def inputs(lib, pandas, grouped, rows):
    import numpy as np

    i = np.arange(rows, dtype=np.int64)
    if grouped:
        size, extra = divmod(rows, SITES)
        keys = np.arange(SITES, dtype=np.int64)
        site = np.repeat(keys, size + (keys < extra))
        rank = i - (site * size + np.minimum(site, extra))
    else:
        rank, site = np.divmod(i, SITES)
    tick = rank * 11 - 7
    offset = rank * 5 % 7 + site * 9 // SITES - 7
    y = rank * SITES + site + 1
    if pandas:
        y = lib.array(y, dtype="Int64")  # Unmatched rows retain integer dtype.
    return (lib.DataFrame(dict(site=site, ts=tick + offset, x=i)),
            lib.DataFrame(dict(site=site, ts=tick, y=y)))


def join(lib, pandas, grouped, strategy, left, right):
    if pandas:
        if grouped:
            left = left.sort_values("ts", kind="stable")
            right = right.sort_values("ts", kind="stable")
        out = lib.merge_asof(left, right, on="ts", by="site", direction=strategy,
                             tolerance=TOLERANCE)
        return out.sort_values("x", kind="stable") if grouped else out
    # Both layouts are ascending per site, including when global time resets.
    return left.join_asof(right, on="ts", by="site", strategy=strategy,
                          tolerance=TOLERANCE, check_sortedness=False)


def validate(pandas, strategy, left, result):
    """Round to a right-grid tick and check all output columns in bounded chunks."""
    import numpy as np

    if len(result) != len(left) or list(result.columns) != ["site", "ts", "x", "y"]:
        raise ValueError("unexpected as-of join shape or columns")
    weighted = position = hits = 0
    for start in range(0, len(left), 16384):
        end = min(len(left), start + 16384)
        src = left[start:end]
        part = result.iloc[start:end] if pandas else result[start:end]
        for key in ("site", "ts", "x"):
            if not np.array_equal(src[key].to_numpy(), part[key].to_numpy()):
                raise ValueError(f"changed {key} in rows {start}..{end}")
        ts = src["ts"].to_numpy()
        rank = (ts + 7 + (5 if strategy == "nearest" else 0)) // 11
        row = rank * SITES + src["site"].to_numpy()
        valid = (row >= 0) & (row < len(left)) & (np.abs(ts - (rank * 11 - 7)) <= TOLERANCE)
        want = np.where(valid, row + 1, 0)
        y = part["y"]
        if pandas:
            actual, nulls = y.to_numpy(dtype=np.int64, na_value=0), int(y.isna().sum())
        else:
            actual, nulls = y.fill_null(0).to_numpy(), y.null_count()
        if nulls != np.count_nonzero(~valid) or not np.array_equal(actual, want):
            raise ValueError(f"wrong as-of matches in rows {start}..{end}")
        weights = np.arange(start + 1, end + 1, dtype=np.int64)
        weighted += int(weights @ actual)
        position += int(weights @ (part["x"].to_numpy() + 1))
        hits += len(actual) - nulls
    return len(result), weighted, [position, hits]


def peer(engine, mode, rows, batch):
    pandas = engine == "pandas"
    if pandas:
        import pandas as lib
    else:
        import polars as lib
    grouped = mode.startswith("matchtime_grouped_")
    strategy = mode.rsplit("_", 1)[1]
    left, right = inputs(lib, pandas, grouped, rows)
    start = time.perf_counter_ns()
    result = join(lib, pandas, grouped, strategy, left, right)
    elapsed = time.perf_counter_ns() - start
    return (*validate(pandas, strategy, left, result), elapsed)
