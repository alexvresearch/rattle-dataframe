"""Check the bytes printed by ./run tests/list_ipc_write.rt with PyArrow 27."""
import json
import sys

import pyarrow as pa


def check(payload, file, fixture):
    name, item, offsets, validity, children = fixture
    source = pa.BufferReader(payload)
    if file:
        reader = pa.ipc.open_file(source)
        assert reader.num_record_batches == 1
        batch = reader.get_batch(0)
    else:
        reader = pa.ipc.open_stream(source)
        (batch,) = list(reader)
        assert source.tell() == len(payload)
    batch.validate(full=True)
    assert batch.num_columns == 1 and batch.num_rows == len(validity)
    field = reader.schema.field(0)
    assert field.name == name and field.nullable and pa.types.is_list(field.type)
    child = field.type.value_field
    assert child.name == item and child.nullable and child.type == pa.int64()
    column = batch.column(0)
    assert column.offsets.to_pylist() == offsets
    assert column.is_valid().to_pylist() == validity
    assert column.values.to_pylist() == children
    assert column.to_pylist() == [
        children[offsets[i]:offsets[i + 1]] if present else None
        for i, present in enumerate(validity)
    ]


fixtures = [
    ("samples", "value", [0, 3, 4, 4, 5, 7, 7, 7, 7, 7],
     [True, False, True, True, True, False, True, True, False],
     [1, None, -3, 77, None, -(2**63), 2**63 - 1]),
    ("items", "item", [0], [], []),
    ("measurements", "sample", [0, 0, 1], [True, True], [7]),
]
log = sys.stdin if len(sys.argv) == 1 else open(sys.argv[1], encoding="utf-8")
lines = [line.strip() for line in log]
assert "list IPC writer checks passed" in lines
for label in ("list-stream", "list-file"):
    packets = [bytes(json.loads(line.split(" ", 1)[1])) for line in lines if line.startswith(label + " ")]
    assert len(packets) == len(fixtures)
    for data, fixture in zip(packets, fixtures):
        check(data, label == "list-file", fixture)
    print(f"PyArrow {pa.__version__} read {label} lengths {[len(data) for data in packets]}")
