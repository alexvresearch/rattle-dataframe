"""Print PyArrow 27 fixtures with --emit, or validate a Rattle struct IPC test log."""
import argparse
import json
from pathlib import Path
import sys
import textwrap

import pyarrow as pa


def example():
    children = [
        pa.array([10, 99, None, None, -(2**63)], pa.int64()),
        pa.array(["雪", "hidden", None, "", "élan"], pa.string()),
        pa.array([-0.0, -4.5, None, 1.25, 5e-324], pa.float64()),
    ]
    column = pa.StructArray.from_arrays(children, names=["id", "tag", "value"],
                                        mask=pa.array([False, True, False, False, False]))
    return pa.record_batch([column], names=["sample"])


def generate(label, batch, file):
    sink = pa.BufferOutputStream()
    writer = pa.ipc.new_file if file else pa.ipc.new_stream
    with writer(sink, batch.schema) as out:
        out.write_batch(batch)
    data = sink.getvalue().to_pybytes()
    values = textwrap.fill(", ".join(map(str, data)) + ",", width=95,
                           initial_indent="    ", subsequent_indent="    ")
    return f"const {label.upper()}: &[u8] = &[\n{values}\n];"


def check(data, expected, file):
    source = pa.BufferReader(data)
    if file:
        reader = pa.ipc.open_file(source)
        assert reader.num_record_batches == 1
        batch = reader.get_batch(0)
    else:
        batch, = list(pa.ipc.open_stream(source))
        assert source.tell() == len(data)
    batch.validate(full=True)
    assert batch.schema.equals(expected.schema, check_metadata=True)
    got = batch.column(0)
    want = expected.column(0)
    assert got.to_pylist() == want.to_pylist()
    assert got.is_valid().equals(want.is_valid())
    for i in (0, 1):
        assert got.field(i).equals(want.field(i))
    assert got.field(2).view(pa.uint64()).equals(want.field(2).view(pa.uint64()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("log", nargs="?")
    args = parser.parse_args()
    assert pa.__version__ == "27.0.0", pa.__version__
    batch = example()
    if not args.emit:
        log = Path(args.log).read_text() if args.log else sys.stdin.read()
        lines = [line.strip() for line in log.splitlines()]
        assert "ok struct IPC" in lines
        source = Path(__file__).with_name("struct_ipc.rt").read_text()
    for label, file in (("struct_stream", False), ("struct_file", True)):
        fixture = generate(label, batch, file)
        if args.emit:
            print(fixture)
        else:
            assert fixture in source, label
            packet, = [s.split(" ", 1)[1] for s in lines if s.startswith(label + " ")]
            data = bytes(json.loads(packet))
            check(data, batch, file)
            print(f"PyArrow {pa.__version__} checked {label} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
