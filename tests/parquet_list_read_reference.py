"""Reproduce the one- and two-page files in parquet_list_read.rt with pyarrow==27.0.0."""
import re
from pathlib import Path
from zlib import crc32

import pyarrow as pa
import pyarrow.parquet as pq

if pa.__version__ != "27.0.0":
    raise RuntimeError("Use pyarrow==27.0.0")

source = Path(__file__).with_name("parquet_list_read.rt").read_text()
samples = [[1, None, -3], None, [], [4], [None], [2**42, -8], [], None]
other = [[5], None, [None], [], [1, 2], [], [-4], [9]]
for name, data in (
    ("independent", {"samples": samples}),
    ("project", {"samples": samples, "other": other}),
    ("multi", {"samples": samples}),
):
    table = pa.table({key: pa.array(rows, type=pa.list_(pa.int64())) for key, rows in data.items()})
    out = pa.BufferOutputStream()
    options = {"max_rows_per_page": 4, "write_page_checksum": True} if name == "multi" else {}
    pq.write_table(table, out, compression="NONE", use_dictionary=False, data_page_version="2.0",
                   write_statistics=False, store_schema=False, row_group_size=8, **options)
    payload = out.getvalue().to_pybytes()
    match = re.search(rf"fn {name}\(\).*?vec!\[([\d,\s]+)\]", source, re.S)
    assert match is not None
    assert bytes(map(int, re.findall(r"\d+", match[1]))) == payload
    reader = pq.ParquetFile(pa.BufferReader(payload))
    assert reader.num_row_groups == 1
    if name == "multi":
        assert reader.metadata.row_group(0).column(0).num_values == 11
        # Independently check the CRC for the invalid continuation test.
        body = bytearray(payload[91:112])
        body[1], body[5] = 1, 3
        zigzag = sum((byte & 127) << (7 * i) for i, byte in enumerate([203, 182, 154, 66]))
        signed = (zigzag >> 1) ^ -(zigzag & 1)
        assert crc32(body) == (signed & 0xffffffff)
    for field, rows in data.items():
        assert reader.read(columns=[field]).to_pydict() == {field: rows}
    print(f"{name}: {len(payload)} bytes, {table.num_columns} columns")
