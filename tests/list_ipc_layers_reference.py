"""Generate Arrow 27 fixtures with --emit, or check the two-level list test log."""
import argparse
import json
from pathlib import Path
import sys
import textwrap

import pyarrow as pa


FIXTURES = {
    "int": pa.array([10, None, 98, 99, -(2**63), 0, 2**63-1], pa.int64()),
    "text": pa.array(["naïve", None, "inner", "outer", "", "雪", "🌊"], pa.string()),
    "real": pa.array([-0.0, None, -4.5, 7.25, 5e-324, sys.float_info.max, float("inf")], pa.float64()),
}


def layer(offsets, values, name, nulls):
    field = pa.field(name, values.type, nullable=True)
    return pa.ListArray.from_arrays(pa.array(offsets, pa.int32()), values,
                                    type=pa.list_(field), mask=pa.array(nulls))


def expected(child):
    items = layer([0, 2, 3, 3, 4, 5, 7], child, "value",
                  [False, True, False, False, False, False])
    groups = layer([0, 3, 4, 4, 6], items, "items", [False, True, False, False])
    return pa.record_batch([groups], names=["groups"])


def generate(label, batch, file):
    sink = pa.BufferOutputStream()
    writer = pa.ipc.new_file if file else pa.ipc.new_stream
    with writer(sink, batch.schema) as out:
        out.write_batch(batch)
    data = sink.getvalue().to_pybytes()
    values = textwrap.fill(", ".join(map(str, data)) + ",", width=95,
                           initial_indent="    ", subsequent_indent="    ")
    return f"const {label.upper()}: &[u8] = &[\n{values}\n];"


def verify(data, batch, file):
    source = pa.BufferReader(data)
    if file:
        reader = pa.ipc.open_file(source)
        assert reader.num_record_batches == 1
        decoded = reader.get_batch(0)
    else:
        decoded, = list(pa.ipc.open_stream(source))
        assert source.tell() == len(data)
    decoded.validate(full=True)
    assert decoded.schema.equals(batch.schema, check_metadata=True)
    actual = decoded.column(0)
    wanted = batch.column(0)
    assert actual.to_pylist() == wanted.to_pylist()
    for _ in range(2):
        assert actual.offsets.equals(wanted.offsets)
        assert actual.is_valid().equals(wanted.is_valid())
        actual, wanted = actual.values, wanted.values
    if pa.types.is_float64(wanted.type):
        assert actual.view(pa.uint64()).equals(wanted.view(pa.uint64()))
    else:
        assert actual.equals(wanted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("log", nargs="?")
    args = parser.parse_args()
    assert pa.__version__ == "27.0.0", pa.__version__
    if not args.emit:
        log = Path(args.log).read_text() if args.log else sys.stdin.read()
        lines = [line.strip() for line in log.splitlines()]
        assert "ok two-level IPC lists" in lines
        source = Path(__file__).with_name("list_ipc_layers.rt").read_text()
    for key, child in FIXTURES.items():
        batch = expected(child)
        for file in [False, True]:
            label = key + ("_file" if file else "_stream")
            fixture = generate(label, batch, file)
            if args.emit:
                print(fixture)
            else:
                assert fixture in source, label
                packet, = [s.split(" ", 1)[1] for s in lines if s.startswith(label + " ")]
                data = bytes(json.loads(packet))
                verify(data, batch, file)
                print(f"PyArrow {pa.__version__} checked {label} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
