"""Independent two-pass Pearson calculation for the nullable matrix test."""
from decimal import Decimal as D, localcontext


def pearson(xs, ys):
    pairs = [(D(x), D(y)) for x, y in zip(xs, ys) if x is not None and y is not None]
    n = len(pairs)
    if n < 2:
        return n, None
    # Multiply deviations by n, avoiding rounded division by the count.
    sx = sum(x for x, _ in pairs)
    sy = sum(y for _, y in pairs)
    centered = [(n*x - sx, n*y - sy) for x, y in pairs]
    cross = sum(a*b for a, b in centered)
    width = (sum(a*a for a, _ in centered) * sum(b*b for _, b in centered)).sqrt()
    return n, float(cross / width) if width else None


base = 2**53
columns = [
    [base, base-1, None, base-4, base-9, base-7],
    [1e16, 1e16+2, 1e16+4, 1e16+6, None, 1e16+10],
    [-1.5, 0.25, 1.0, None, 3.5, -2.0],
    [9, None, 2, 11, -6, 0],
]
with localcontext() as ctx:
    ctx.prec = 90
    for column in columns:
        print([pearson(column, other) for other in columns])
