"""Verify non-byte-aligned batches, timestamp metadata, joins and numeric nulls."""
import os
import struct
import sys

import pyarrow as pa
import pyarrow.parquet as pq


def send(data):
    sys.stdout.buffer.write(struct.pack("<I", len(data)))
    sys.stdout.buffer.write(data)


def ipc(data, file=False):
    sink = pa.BufferOutputStream()
    options = pa.ipc.IpcWriteOptions(compression=os.getenv("TEST_COMPRESSION", None if file else "lz4"))
    with (pa.ipc.new_file if file else pa.ipc.new_stream)(sink, data.schema, options=options) as writer:
        writer.write_table(data, max_chunksize=117)
    send(sink.getvalue())


clock = pa.timestamp("us", tz="UTC")
n = 1025
ticks = [i // 3 - 10 for i in range(n)]
site = [i % 3 for i in range(n)]
values = [None if i % 11 == 0 else 2 * i for i in range(n)]
table = pa.table({
    "site": site, "t": pa.array(ticks, clock), "value": values,
    "count": pa.array(values, pa.int32()),
    "valid": [None if i % 7 == 0 else i % 2 == 0 for i in range(n)],
    "date": pa.array(values, pa.date32()),
    "f": pa.array(values, pa.float32()), "d": pa.array(values, pa.float64()),
})
if sys.argv[1] == "write":
    ipc(table)
    ipc(table, file=True)
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink, compression=os.getenv("TEST_COMPRESSION", "snappy"), row_group_size=117, data_page_version="2.0")
    send(sink.getvalue())
    ipc(pa.table({"site": [1, 0, 1, 2], "t": pa.array([3, -5, 3, 110], clock),
                  "offset": [2, 1, 4, 3]}))
    ipc(pa.table({"site": [0, 1], "region": ["west", "east"]}))
elif sys.argv[1] == "check":
    result = pa.ipc.open_stream(sys.stdin.buffer).read_all()
    offsets = [([1, 4, 3][key] if 0 <= tick - [-5, 3, 110][key] <= 120 else None)
               for key, tick in zip(site, ticks)]
    expected = table.append_column("doubled", pa.array([v * 2 if v is not None else None for v in values]))
    expected = expected.append_column("offset", pa.array(offsets))
    expected = expected.append_column("region", pa.array([["west", "east", None][key] for key in site]))
    if not result.equals(expected):
        raise AssertionError(result)
    print(f"ok {n} PyArrow rows through packed IPC and Parquet, expressions and chained joins")
else:
    raise ValueError(sys.argv[1])
