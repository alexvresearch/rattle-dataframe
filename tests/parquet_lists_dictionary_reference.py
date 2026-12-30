"""Reproduce the nullable dictionary LIST fixtures with pyarrow==27.0.0."""
import re
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

if pa.__version__ != "27.0.0":
    raise RuntimeError("Use pyarrow==27.0.0")

word = "測定" * 48
tables = {
    "compressed": pa.table({
        "labels": [[word, None, ""], None, [], [word], [None], ["lake", word], [], None],
        "counts": [[42] * 32, None, [None], [], [None, -1], [9] * 32, None, []],
    }),
    "numbers": pa.table({
        "samples": [[1.25, None, -3.5, 1.25], [7.0], [None], None, [], [None]],
    }),
}
for name, table in tables.items():
    sink = pa.BufferOutputStream()
    compressed = name == "compressed"
    pq.write_table(table, sink, compression="snappy" if compressed else "NONE",
                   use_dictionary=True, data_page_version="2.0", write_statistics=False,
                   store_schema=False, max_rows_per_page=4 if compressed else 3,
                   write_page_checksum=compressed)
    payload = sink.getvalue().to_pybytes()
    reader = pq.ParquetFile(pa.BufferReader(payload), page_checksum_verification=True)
    assert reader.read().equals(table)
    group = reader.metadata.row_group(0)
    for i in range(group.num_columns):
        chunk = group.column(i)
        assert "RLE_DICTIONARY" in chunk.encodings
        assert chunk.dictionary_page_offset < chunk.data_page_offset
        if compressed:
            assert chunk.compression == "SNAPPY"
    if sys.argv[1:] == ["--emit"]:
        print(f"fn {name}() -> Vec<u8> {{\n    vec![")
        for pos in range(0, len(payload), 16):
            print("        " + ", ".join(map(str, payload[pos:pos + 16])) + ",")
        print("    ]\n}\n")
    else:
        source = Path(__file__).with_name("parquet_lists_dictionary.rt").read_text()
        match = re.search(rf"fn {name}\(\).*?vec!\[([\d,\s]+)\]", source, re.S)
        assert match and bytes(map(int, re.findall(r"\d+", match[1]))) == payload
        print(f"{name}: {len(payload)} bytes")
