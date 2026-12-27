"""Rank carrier and depot pairs by the number of severely late shipments."""
import json
import random
import time

ROWS = 120_000
PATH = "shipments.csv"
FIELDS = ["carrier", "depot", "late", "minutes", "worst", "cents"]


def describe():
    import pandas as pd

    return dict(peer="pandas", version=pd.__version__, rows=ROWS, carriers=12, depots=80,
                parser="C", dtype="int64", threshold_minutes=60, batch_rows_rattle=16384)


def setup():
    rng = random.Random(4319)
    with open(PATH, "w", encoding="ascii") as out:
        out.write("carrier,depot,promised,actual,freight_cents\n")
        for _ in range(ROWS):
            carrier = rng.randrange(1, 13)
            # Eight hubs handle half the volume.
            depot = rng.randrange(1, 9) if rng.randrange(2) else rng.randrange(9, 81)
            promised = rng.randrange(1, 5) * 1440
            delay = rng.randrange(-180, 61) if rng.randrange(5) else rng.randrange(61, 1441)
            cents = rng.randrange(500, 25001)
            out.write(f"{carrier},{depot},{promised},{promised + delay},{cents}\n")


def report(pd):
    shipments = pd.read_csv(PATH, engine="c", dtype="int64", na_filter=False)
    shipments["delay"] = shipments["actual"] - shipments["promised"]
    late = shipments.loc[shipments["delay"] > 60]
    totals = late.groupby(["carrier", "depot"], sort=False, as_index=False).agg(
        late=("delay", "size"), minutes=("delay", "sum"),
        worst=("delay", "max"), cents=("freight_cents", "sum"),
    )
    return totals.sort_values(["late", "carrier", "depot"], ascending=[False, True, True])


def peer():
    import pandas as pd

    report(pd)
    start = time.perf_counter_ns()
    ranked = report(pd)
    elapsed = time.perf_counter_ns() - start
    if list(ranked.columns) != FIELDS:
        raise ValueError("unexpected pandas report columns")
    return elapsed, list(ranked.itertuples(index=False, name=None))


def check(lines, expected):
    if not expected or len(lines) != len(expected):
        raise ValueError(f"expected {len(expected)} groups, got {len(lines)}")
    for i, (line, row) in enumerate(zip(lines, expected)):
        pairs = json.loads(line, object_pairs_hook=list)
        if (pairs != list(zip(FIELDS, row)) or any(type(v) is not int for _, v in pairs)):
            raise ValueError(f"rank {i + 1}: expected {row}, got {line!r}")
    return dict(groups=len(lines), late=sum(row[2] for row in expected), fields=len(FIELDS))
