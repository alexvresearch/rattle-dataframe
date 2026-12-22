"""Grouped trailing means and nonempty fixed-time bins on interleaved sites."""
from collections import deque
import time

MODES = ("timed_regular", "timed_bursty", "timed_resample")
WIDTH = 1024
BIN = 512


def fixture(mode, rows, batch):
    info = dict(bytes_read=0, unit="ms", timezone="naive",
                values="Int64 x = 17*i % 1009 + 1, i starts at zero")
    if mode == "timed_resample":
        return dict(info, sites=min(1 + rows // 5, 32),
                    query="Sum per site and nonempty epoch-aligned [start,end) bin, "
                    "in first appearance order.", width_ms=BIN,
                    site="Four rows of five at site 0, fifth cycles over sites 1..31.",
                    timestamp="i + 1328*(i//193) - 2120")
    return dict(info, sites=min(rows, 32), query="Mean per site over (t-width,t], in input order.",
                width_ms=WIDTH, site="i % 32",
                timestamp="i - 1536" if mode == "timed_regular"
                else "i + 59*(i//191) + 2048*(i//1729) - 1536")


def reference(mode, rows, batch):
    """Scalar integer oracle, independent of either dataframe API."""
    bins = {}
    windows = [deque() for _ in range(32)]
    sums = [0] * 32
    check = total = digest = 0
    for i in range(rows):
        value = i * 17 % 1009 + 1
        if mode == "timed_resample":
            site = 0 if i % 5 != 4 else 1 + i // 5 % 31
            tick = i + 1328 * (i // 193) - 2120
            key = site, tick // BIN * BIN
            bins[key] = bins.get(key, 0) + value
            continue
        site = i % 32
        tick = i - 1536
        if mode == "timed_bursty":
            tick += 59 * (i // 191) + 2048 * (i // 1729)
        window = windows[site]
        while window and window[0][0] <= tick - WIDTH:
            sums[site] -= window.popleft()[1]
        window.append((tick, value))
        sums[site] += value
        # At most 32 observations. No mean falls on a half step of this grid.
        fixed = (sums[site] * 65536 + len(window) // 2) // len(window)
        check += fixed * (i % 997 + 1)
        total += fixed
        digest = fold(digest, fixed)
    if mode != "timed_resample":
        return rows, check, [total, digest]
    sites = ticks = 0
    for j, ((site, tick), value) in enumerate(bins.items()):
        weight = j % 997 + 1
        sites += site * weight
        ticks += tick * weight
        check += value * weight
        total += value
        digest = fold(fold(fold(digest, site), tick), value)
    return len(bins), check, [total, digest, sites, ticks]


def fold(digest, value):
    return ((digest ^ value) * 1099511628211) & 0xffffffffffffffff


def peer(engine, mode, rows, batch):
    import numpy as np

    if engine == "pandas":
        import pandas as lib
    else:
        import polars as lib
    i = np.arange(rows, dtype=np.int64)
    if mode == "timed_resample":
        site = np.where(i % 5 == 4, (i // 5) % 31 + 1, 0)
        tick = i + i // 193 * 1328 - 2120
    else:
        site = i % 32
        tick = i - 1536
        if mode == "timed_bursty":
            tick += i // 191 * 59 + i // 1729 * 2048
    frame = lib.DataFrame(dict(site=site, ts=tick.astype("datetime64[ms]"), x=i * 17 % 1009 + 1))
    del i, tick, site
    if mode == "timed_resample":
        return resample(lib, engine, frame)
    return rolling(lib, engine, frame)


def rolling(lib, engine, frame):
    import numpy as np

    width = f"{WIDTH}ms"
    start = time.perf_counter_ns()
    if engine == "pandas":
        result = (frame.groupby("site", sort=False).rolling(width, on="ts", closed="right")
                  .mean()["x"].droplevel(0).reindex(frame.index))
    else:
        result = frame.select(lib.col("x").rolling_mean_by("ts", width, closed="right")
                              .over("site")).to_series()
    ns = time.perf_counter_ns() - start
    fixed = (result.to_numpy() * 65536 + 0.5).astype(np.int64)
    digest = 0
    for value in memoryview(fixed):
        digest = fold(digest, value)
    weights = np.arange(len(fixed), dtype=np.int64) % 997 + 1
    return len(fixed), int(fixed @ weights), [int(fixed.sum()), digest], ns


def resample(lib, engine, frame):
    import numpy as np

    width = f"{BIN}ms"
    start = time.perf_counter_ns()
    if engine == "pandas":
        result = (frame.groupby(["site", frame.ts.dt.floor(width)], sort=False)
                  .x.sum().reset_index())
    else:
        result = (frame.group_by("site", lib.col("ts").dt.truncate(width), maintain_order=True)
                  .agg(lib.col("x").sum()))
    ns = time.perf_counter_ns() - start
    sites = result["site"].to_numpy()
    ticks = result["ts"].to_numpy().astype("datetime64[ms]").astype(np.int64)
    values = result["x"].to_numpy()
    digest = 0
    for site, tick, value in zip(memoryview(sites), memoryview(ticks), memoryview(values)):
        digest = fold(fold(fold(digest, site), tick), value)
    weights = np.arange(len(values), dtype=np.int64) % 997 + 1
    details = [int(values.sum()), digest, int(sites @ weights), int(ticks @ weights)]
    return len(values), int(values @ weights), details, ns
