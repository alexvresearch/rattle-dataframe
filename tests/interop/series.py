"""Cross-read reordered Parquet and IPC sources and check the joined output."""
import struct
import sys

import pyarrow as pa
import pyarrow.parquet as pq


def ipc(table):
    sink = pa.BufferOutputStream()
    options = pa.ipc.IpcWriteOptions(compression="lz4")
    with pa.ipc.new_stream(sink, table.schema, options=options) as writer:
        writer.write_table(table, max_chunksize=127)
    return sink.getvalue()


def send(buffer):
    sys.stdout.buffer.write(struct.pack("<I", len(buffer)))
    sys.stdout.buffer.write(buffer)


clock = pa.timestamp("ms", tz="UTC")
if sys.argv[1] == "write":
    old = pa.table({"id": [1, 2], "t": pa.array([-1, 1], type=clock),
                    "value": [4, 6], "status": ["ok", None]})
    sink = pa.BufferOutputStream()
    pq.write_table(old, sink, compression="snappy", row_group_size=1, data_page_version="2.0")
    send(sink.getvalue())
    send(ipc(pa.table({"value": pa.array([9, None, 7, 12], type=pa.int32()),
                       "t": pa.array([0, 1, 2, 4], type=clock), "id": [1, 2, 1, 2]})))
    send(ipc(pa.table({"id": range(1021), "value": pa.array(
        [None if i % 7 == 0 else -i for i in range(1021)], type=pa.int32())})))
elif sys.argv[1] == "check":
    output = pa.ipc.open_stream(sys.stdin.buffer).read_all()
    expected = pa.table({
        "id": [1, 1, 2, 1, 1, 2],
        "t": pa.array([-4, -4, 0, 0, 0, 4], type=clock),
        "total": [4, 4, 12, 29, 29, 12],
        "rated": [1, 1, 0, 0, 0, 0],
        "label": ["A", "C", None, "A", "C", None],
    })
    if not output.equals(expected):
        raise AssertionError(output)
    print("ok PyArrow mixed schemas, compact IPC, grouped time windows, resampling and duplicate joins")
else:
    raise ValueError(sys.argv[1])
