"""Generate Arrow 27 fixtures with --emit, or check the typed list test log."""
import argparse
import json
from pathlib import Path
import struct
import sys
import textwrap

import pyarrow as pa


OFFSETS = [0, 3, 4, 4, 8]
VALID = [True, False, True, True]
FIXTURES = {
    "text": pa.array(["naïve", None, "", "hidden", "雪", "\x00", "🌊", "é"], pa.string()),
    "real": pa.array([-0.0, None, 1.25, -3.5, 5e-324, sys.float_info.max,
                      float("inf"), struct.unpack("<d", bytes.fromhex("420000000000f87f"))[0]],
                     pa.float64()),
}


def expected(child):
    array = pa.ListArray.from_arrays(pa.array(OFFSETS, pa.int32()), child,
                                     mask=pa.array([not flag for flag in VALID]))
    return pa.record_batch([array], names=["samples"])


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
    assert actual.offsets.to_pylist() == OFFSETS
    assert actual.is_valid().to_pylist() == VALID
    child = batch.column(0).values
    assert actual.values.is_valid().equals(child.is_valid())
    if pa.types.is_float64(child.type):
        assert actual.values.view(pa.uint64()).equals(child.view(pa.uint64()))
    else:
        assert actual.values.equals(child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("log", nargs="?")
    args = parser.parse_args()
    assert pa.__version__ == "27.0.0", pa.__version__
    if not args.emit:
        log = Path(args.log).read_text() if args.log else sys.stdin.read()
        lines = [line.strip() for line in log.splitlines()]
        assert "ok typed IPC lists" in lines
        source = Path(__file__).with_name("list_ipc_typed.rt").read_text()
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
