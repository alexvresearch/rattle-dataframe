"""Generate independently encoded Struct fixtures and check Rattle writer output."""
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

if pa.__version__ != "27.0.0":
    raise RuntimeError("Use pyarrow==27.0.0")


def samples(mask):
    record = pa.StructArray.from_arrays([
        pa.array([10, None, None, None, -(2**63)], pa.int64()),
        pa.array(["雪", None, None, "", "élan"], pa.string()),
        pa.array([-0.0, None, None, 1.25, 5e-324], pa.float64()),
    ], names=["id", "tag", "value"], mask=pa.array(mask))
    return pa.table({"sample": record})


def encode(table):
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink, compression="NONE", use_dictionary=False,
                   data_page_version="2.0", write_statistics=False, store_schema=False,
                   max_rows_per_page=3, row_group_size=5, write_page_checksum=True)
    return sink.getvalue().to_pybytes()


def first_chunk(data):
    col = pq.ParquetFile(pa.BufferReader(data)).metadata.row_group(0).column(0)
    assert col.data_page_offset == 4
    return data[4:4 + col.total_compressed_size]


want = samples([False, True, False, False, False])
regular = encode(want)
# Move a null record without changing any scalar. The first column and
# its CRC remain valid, but it now disagrees with both of its siblings.
other = first_chunk(encode(samples([False, False, True, False, False])))
first = first_chunk(regular)
assert first != other and len(first) == len(other)
conflict = regular[:4] + other + regular[4 + len(first):]


def fixture(name, raw):
    lines = [f"fn {name}() -> Vec<u8> {{", "    vec!["]
    for i in range(0, len(raw), 16):
        lines.append("        " + ", ".join(map(str, raw[i:i + 16])) + ",")
    return "\n".join(lines + ["    ]", "}"])


if sys.argv[1:] == ["--emit"]:
    print(fixture("external", regular))
    print(fixture("inconsistent", conflict))
    print(f"const FIRST_END: usize = {len(first) + 4};")
elif sys.argv[1:] == ["--check"]:
    line = input()
    assert line.startswith("sample ")
    raw = bytes(map(int, line.split()[1:]))
    reader = pq.ParquetFile(pa.BufferReader(raw), page_checksum_verification=True)
    assert reader.num_row_groups == 1
    assert reader.schema_arrow.equals(want.schema)
    for i, name in enumerate(["id", "tag", "value"]):
        col = reader.metadata.row_group(0).column(i)
        assert col.path_in_schema == "sample." + name and col.num_values == 5
        assert reader.schema.column(i).max_definition_level == 2
        assert reader.schema.column(i).max_repetition_level == 0
    table = reader.read()
    table.validate(full=True)
    assert table.equals(want)
    got = table.column(0).combine_chunks()
    assert got.is_valid().equals(want.column(0).combine_chunks().is_valid())
    assert got.field("value").view(pa.uint64()).equals(
        want.column(0).combine_chunks().field("value").view(pa.uint64()))
    print(f"sample {len(raw)} bytes, all three paths and record validity checked")
else:
    source = Path(__file__).with_name("parquet_structs.rt").read_text()
    assert fixture("external", regular) in source
    assert fixture("inconsistent", conflict) in source
    assert f"const FIRST_END: usize = {4 + len(first)};" in source
    print(f"sample and conflicting sibling masks, {len(regular)} bytes each")
