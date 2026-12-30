"""Reproduce the compressed nullable V2 fixture with pyarrow==27.0.0."""
import re
import sys
from zlib import crc32
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

if pa.__version__ != "27.0.0":
    raise RuntimeError("Use pyarrow==27.0.0")

word = "測定" * 64
columns = {
    "labels": [[word, None, ""], None, [], [word], [None], [word, "end"], [], None],
    "counts": [[42] * 32, None, [None], [], [None, -1], [9] * 32, None, []],
}
table = pa.table(columns)
sink = pa.BufferOutputStream()
pq.write_table(table, sink, compression="snappy", use_dictionary=False,
               data_page_version="2.0", write_statistics=False, store_schema=False,
               row_group_size=8, max_rows_per_page=4, write_page_checksum=True)
payload = sink.getvalue().to_pybytes()
reader = pq.ParquetFile(pa.BufferReader(payload), page_checksum_verification=True)
assert reader.read().equals(table)
group = reader.metadata.row_group(0)
for i in range(2):
    chunk = group.column(i)
    assert chunk.compression == "SNAPPY"
    assert chunk.total_compressed_size < chunk.total_uncompressed_size
# Check the replacement CRC used to reach Snappy's size validation.
damaged = bytearray(payload[35:96])
damaged[5] = 142
zigzag = sum((b & 127) << (7 * i) for i, b in enumerate([196, 220, 168, 196, 14]))
assert crc32(damaged) == (((zigzag >> 1) ^ -(zigzag & 1)) & 0xffffffff)
if sys.argv[1:] == ["--file"]:
    sys.stdout.buffer.write(payload)
elif sys.argv[1:] == ["--emit"]:
    print("fn snappy() -> Vec<u8> {\n    vec![")
    for pos in range(0, len(payload), 16):
        print("        " + ", ".join(map(str, payload[pos:pos + 16])) + ",")
    print("    ]\n}")
else:
    source = Path(__file__).with_name("parquet_lists_snappy.rt").read_text()
    match = re.search(r"fn snappy\(\).*?vec!\[([\d,\s]+)\]", source, re.S)
    assert match and bytes(map(int, re.findall(r"\d+", match[1]))) == payload
    print(f"{len(payload)} bytes, two Snappy columns")
