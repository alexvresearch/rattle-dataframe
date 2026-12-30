"""Regenerate the checked-in inputs with --emit, or verify a decimal_ipc.rt log."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import sys
import textwrap

import pyarrow as pa


def example(dtype):
    high = 10 ** dtype.precision - 1
    units = [10, None, -high, high, 0]
    child = pa.array([Decimal(n).scaleb(-dtype.scale) if n is not None else None
                      for n in units], type=dtype)
    values = pa.ListArray.from_arrays(pa.array([0, 2, 3, 3, 5], pa.int32()), child,
        type=pa.list_(pa.field("amount", dtype)), mask=pa.array([False, True, False, False]))
    return pa.record_batch([values], names=["orders"])


def generate(batch, file):
    output = pa.BufferOutputStream()
    writer = pa.ipc.new_file if file else pa.ipc.new_stream
    with writer(output, batch.schema) as stream:
        stream.write_batch(batch)
    return output.getvalue().to_pybytes()


def verify(data, batch, file):
    source = pa.BufferReader(data)
    if file:
        reader = pa.ipc.open_file(source)
        assert reader.num_record_batches == 1
        actual = reader.get_batch(0)
    else:
        actual, = list(pa.ipc.open_stream(source))
        assert source.tell() == len(data)
    actual.validate(full=True)
    assert actual.schema.equals(batch.schema, check_metadata=True)
    got, want = actual.column(0), batch.column(0)
    assert got.to_pylist() == want.to_pylist()
    assert got.offsets.equals(want.offsets)
    assert got.is_valid().equals(want.is_valid())
    assert got.values.equals(want.values)  # Check the coefficient masked by a null order, too.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("log", nargs="?")
    args = parser.parse_args()
    assert pa.__version__ == "27.0.0", pa.__version__
    if not args.emit:
        log = Path(args.log).read_text() if args.log else sys.stdin.read()
        lines = [s.strip() for s in log.splitlines()]
        assert "ok Decimal64 IPC" in lines
        src = Path(__file__).with_name("decimal_ipc.rt").read_text()
    for label, dtype, file in [
        ("money_stream", pa.decimal64(6, 2), False),
        ("money_file", pa.decimal64(6, 2), True),
        ("default_width", pa.decimal128(6, 2), False),
        ("narrow", pa.decimal32(6, 2), True),
        ("money_wide", pa.decimal64(18, 0), True),
    ]:
        batch = example(dtype)
        packet = generate(batch, file)
        values = textwrap.fill(", ".join(map(str, packet)) + ",", width=95,
                               initial_indent="    ", subsequent_indent="    ")
        fixture = f"const {label.upper()}: &[u8] = &[\n{values}\n];"
        if args.emit:
            print(fixture)
        else:
            assert fixture in src, label
            if label.startswith("money_"):
                payload, = [line.split(" ", 1)[1] for line in lines if line.startswith(label + " ")]
                data = bytes(json.loads(payload))
                verify(data, batch, file)
                print(f"PyArrow {pa.__version__} checked {label} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
