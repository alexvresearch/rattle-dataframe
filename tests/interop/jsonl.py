"""Independent flat object fixtures for the JSON Lines reader and writer."""
from datetime import date, datetime, timedelta, timezone
import json
import random
import struct
import sys


def records():
    rng = random.Random(42)
    places = ["Québec", "𐐷𝄞", "東京", 'station "a"', "\\\n\r\t\0", "", "a\u0301", None]
    for i in range(4097):
        ts = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=(i - 2000) * 7163231)
        zone = timezone(timedelta(minutes=(i % 25 - 12) * 30))
        values = {
            "id": (-(2**63), 2**63 - 1, rng.randrange(-(2**63), 2**63))[i % 3],
            "度": places[i % len(places)],
            "value": [-0.0, 5e-324, 1e300, rng.uniform(-1e3, 1e3)][i % 4],
            "active": bool(i % 2),
            "day": (date(1996, 1, 1) + timedelta(days=i)).isoformat(),
            "ts": ts.astimezone(zone).isoformat(timespec="microseconds"),
        }
        keys = list(values)
        rng.shuffle(keys)
        emitted = {k: values[k] for k in keys if rng.randrange(7)}
        expected = {k: emitted.get(k) for k in values}
        if "ts" in emitted:
            expected["ts"] = ts.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        yield emitted, expected


def check():
    stream = sys.stdin.buffer
    for line, (_, expected) in enumerate(records(), 1):
        raw = stream.readline()
        actual = json.loads(raw)
        if (not raw.endswith(b"\n") or list(actual) != list(expected) or actual != expected
                or any(type(actual[k]) is not type(v) for k, v in expected.items())):
            raise ValueError(f"record {line}: {actual!r} != {expected!r}")
        if actual["value"] is not None:
            if struct.pack("!d", actual["value"]) != struct.pack("!d", expected["value"]):
                raise ValueError(f"changed float bits in record {line}")
    if stream.read(1):
        raise ValueError("unexpected trailing data")
    print(f"ok {line} independent JSON Lines records")


if sys.argv[1] == "write":
    for index, (row, _) in enumerate(records()):
        if index:
            sys.stdout.buffer.write(b"\r\n" if index % 3 else b"\n")
        sys.stdout.buffer.write(json.dumps(row, ensure_ascii=index % 2 == 0).encode())
else:
    check()
