"""Emit PyArrow 27 two-level LIST pages or check the Rattle writer from stdin."""
from pathlib import Path
import re
import sys

import pyarrow as pa
import pyarrow.parquet as pq

if pa.__version__ != "27.0.0":
    raise RuntimeError("Use pyarrow==27.0.0")

kind = pa.list_(pa.list_(pa.int64()))
groups = pa.array([None, [], [None, [], [-2, None]], [[1]],
                   [[2**63 - 1, -2**63], [None], None], None, [[], [0, 1]], []], kind)
other = pa.array([[], None, [], None, [[9]], [[None]], [None], [[]]], kind)
table = pa.table({"other": other, "groups": groups})
sink = pa.BufferOutputStream()
pq.write_table(table, sink, compression="snappy", use_dictionary=["groups.list.element.list.element"],
               data_page_version="2.0", max_rows_per_page=4, write_statistics=False,
               store_schema=False, write_page_checksum=True)
payload = sink.getvalue().to_pybytes()


def check(raw, expected):
    reader = pq.ParquetFile(pa.BufferReader(raw), page_checksum_verification=True)
    assert reader.num_row_groups == 1
    assert reader.read().equals(expected)
    chunk = reader.metadata.row_group(0).column(expected.num_columns - 1)
    assert chunk.path_in_schema == "groups.list.element.list.element"
    assert chunk.physical_type == "INT64" and chunk.num_values == 16
    return chunk


assert "RLE_DICTIONARY" in check(payload, table).encodings
if sys.argv[1:] == ["--emit"]:
    print("fn groups() -> Vec<u8> {\n    vec![")
    for i in range(0, len(payload), 16):
        print("        " + ", ".join(map(str, payload[i:i+16])) + ",")
    print("    ]\n}")
elif sys.argv[1:] == ["--check"]:
    line = input()
    assert line.startswith("groups ")
    encoded = bytes(map(int, line.split()[1:]))
    assert "PLAIN" in check(encoded, pa.table({"groups": groups})).encodings
    print(f"groups: {len(encoded)} bytes, 8 rows, 16 pairs")
else:
    source = Path(__file__).with_name("parquet_lists_layers.rt").read_text()
    match = re.search(r"fn groups\(\).*?vec!\[([\d,\s]+)\]", source, re.S)
    assert match and bytes(map(int, re.findall(r"\d+", match[1]))) == payload
    print(f"groups: {len(payload)} bytes")
