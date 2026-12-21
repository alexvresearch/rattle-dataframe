"""Ordered, materialized joins of equally sized in-memory tables."""
import time


MODES = ("joins_dense", "joins_sparse", "joins_skew", "joins_nullable")


def fixture(mode, rows, batch):
    descriptions = {
        "joins_dense": "Sorted, unique, contiguous keys with a match on every row.",
        "joins_sparse": "Shuffled signed 40-bit keys, unique on each side. Every fourth left key misses.",
        "joins_skew": "One hot key on every eighth left row with four right matches. Other keys match once.",
        "joins_nullable": "Nullable integer pairs with SQL null semantics. pandas drops incomplete right keys inside the timer.",
    }
    return dict(query=descriptions[mode], left_rows=rows, right_rows=rows,
                how="inner" if mode in ("joins_dense", "joins_skew") else "left",
                keys=["id", "kind"] if mode == "joins_nullable" else ["id"],
                validation="Check all keys, payloads and order. Weighted y, weighted x, matched rows.")


def slot(i, rows):
    # 65537 is prime. Keep the map bijective even for a multiple of 65537.
    stride = 1 if rows % 65537 == 0 else 65537
    return (i * stride + rows // 3) % rows


def sparse(i):
    # A reversible bit shuffle and an odd multiplier modulo 2**40.
    return ((i ^ (i >> 7)) * 679536457903 % (1 << 40)) - (1 << 39)


def reference(mode, rows, batch):
    """Enumerate expected source positions directly, without a join or a result table."""
    count = right = left = matches = 0
    step = 8 * max(1, rows // 32)
    for i in range(rows):
        if mode == "joins_sparse":
            hits = (slot(i, rows) if i % 4 else None,)
        elif mode == "joins_skew" and i % 8 == 0:
            hits = range(0, min(rows, 4 * step), step)
        elif mode == "joins_nullable":
            hits = (rows - 1 - i if i % 13 and i % 17 and i % 19 else None,)
        else:
            hits = (i,)
        for j in hits:
            count += 1
            left += count * (i + 1)
            if j is not None:
                right += count * (j + 1)
                matches += 1
    return count, right, [left, matches]


def inputs(engine, mode, rows):
    import numpy as np

    if engine == "pandas":
        import pandas as lib
    else:
        import polars as lib

    def nullable(data, missing):
        if engine == "pandas":
            return lib.arrays.IntegerArray(data, missing)
        return lib.Series(data).set(lib.Series(missing), None)

    i = np.arange(rows, dtype=np.int64)
    if mode == "joins_sparse":
        right = np.empty_like(i)
        right[slot(i, rows)] = sparse(i + (i % 4 == 0) * rows)
        lhs, rhs = dict(id=sparse(i)), dict(id=right)
    elif mode == "joins_skew":
        step = 8 * max(1, rows // 32)
        lhs = dict(id=np.where(i % 8 == 0, 0, i))
        rhs = dict(id=np.where((i % step == 0) & (i < 4 * step), 0, i))
    elif mode == "joins_nullable":
        j = rows - 1 - i
        lhs = dict(id=nullable(i // 8, i % 13 == 0), kind=nullable(i % 8, i % 17 == 0))
        rhs = dict(id=nullable(j // 8, j % 13 == 0), kind=nullable(j % 8, j % 19 == 0))
    else:
        lhs, rhs = dict(id=i), dict(id=i)
    lhs["x"] = i
    rhs["y"] = i
    if engine == "pandas" and mode in ("joins_sparse", "joins_nullable"):
        rhs["y"] = lib.array(i, dtype="Int64")  # Keep unmatched integer output nullable.
    return lib.DataFrame(lhs), lib.DataFrame(rhs)


def join(engine, mode, left, right):
    keys = ["id", "kind"] if mode == "joins_nullable" else ["id"]
    how = "inner" if mode in ("joins_dense", "joins_skew") else "left"
    if engine == "pandas":
        if mode == "joins_nullable":
            right = right.dropna(subset=keys)
        return left.merge(right, how=how, on=keys, sort=False)
    return left.join(right, how=how, on=keys, maintain_order="left_right")


def validate(engine, mode, rows, result):
    """Verify every output column in bounded chunks after stopping the clock."""
    import numpy as np

    names = ["id", "kind", "x", "y"] if mode == "joins_nullable" else ["id", "x", "y"]
    if list(result.columns) != names:
        raise ValueError(f"{mode} unexpected columns: {result.columns}")
    count = left = right = matches = 0
    for start in range(0, rows, 16384):
        x = np.arange(start, min(rows, start + 16384), dtype=np.int64)
        if mode == "joins_skew":
            step = 8 * max(1, rows // 32)
            hot = np.arange(0, min(rows, 4 * step), step)
            x = np.repeat(x, np.where(x % 8 == 0, len(hot), 1))
            key = np.where(x % 8 == 0, 0, x)
            y = x.copy()
            y[key == 0] = np.resize(hot, np.count_nonzero(key == 0))
        elif mode == "joins_sparse":
            key = sparse(x)
            y = np.where(x % 4 == 0, -1, slot(x, rows))
        elif mode == "joins_nullable":
            key = np.where(x % 13 == 0, -1, x // 8)
            kind = np.where(x % 17 == 0, -1, x % 8)
            y = np.where((key < 0) | (kind < 0) | (x % 19 == 0), -1, rows - 1 - x)
        else:
            key = y = x
        expected = [key, kind, x, y] if mode == "joins_nullable" else [key, x, y]
        part = result[count:count + len(x)]
        weights = np.arange(count + 1, count + len(x) + 1, dtype=np.int64)
        for name, wanted in zip(names, expected):
            col = part[name]
            if engine == "pandas":
                nulls = int(col.isna().sum())
                actual = col.to_numpy(dtype=np.int64, na_value=-1)
            else:
                nulls = col.null_count()
                actual = col.fill_null(-1).to_numpy()
            expected_nulls = 0 if mode == "joins_sparse" and name == "id" else np.count_nonzero(wanted == -1)
            if nulls != expected_nulls or not np.array_equal(actual, wanted):
                raise ValueError(f"{mode} {name} changed at or after output row {count}")
            if name == "x":
                left += int(weights @ (actual + 1))
            if name == "y":
                right += int(weights @ (actual + 1))
                matches += len(actual) - nulls
        count += len(x)
    if len(result) != count:
        raise ValueError(f"{mode} expected {count} rows, got {len(result)}")
    return count, right, [left, matches]


def peer(engine, mode, rows, batch):
    left, right = inputs(engine, mode, rows)
    start = time.perf_counter_ns()
    result = join(engine, mode, left, right)
    elapsed = time.perf_counter_ns() - start
    return (*validate(engine, mode, rows, result), elapsed)
