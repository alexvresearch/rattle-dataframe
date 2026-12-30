"""Direct geometric weights, recomputed from the entire observed prefix."""
from decimal import Decimal as D, localcontext


def weighted(values, alpha, minimum):
    present = []
    for x in values:
        if x is None:
            yield None
            continue
        present.append(D(x))
        if len(present) < minimum:
            yield None
            continue
        # The initial observation carries all initial mass.
        n = len(present)
        weights = [(1-alpha)**(n-1)]
        weights.extend(alpha*(1-alpha)**i for i in range(n-2, -1, -1))
        yield sum(w*x for w, x in zip(weights, present)) / sum(weights)


with localcontext() as ctx:
    ctx.prec = 90
    rows = [None, 20, None, 8, -3, None, None, 27, 12, None, -9]
    for alpha in [D("0.25"), D("0.3"), D("0.875")]:
        print(alpha, list(weighted(rows, alpha, 2)))
