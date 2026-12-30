"""Check the exact complete file asserted by tests/parquet_lists.rt with pyarrow==27.0.0."""
import re
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

if pa.__version__ != "27.0.0":
    raise RuntimeError("Use pyarrow==27.0.0")

# Accept the test source on stdin as well, for a read-only oracle process.
source = sys.stdin.read() if sys.argv[1:] == ["-"] else Path(__file__).with_name("parquet_lists.rt").read_text()
match = re.search(r"fn fixture\(\).*?vec!\[([\d,\s]+)\]", source, re.S)
assert match is not None
payload = bytes(map(int, re.findall(r"\d+", match[1])))
reader = pq.ParquetFile(pa.BufferReader(payload))
assert reader.schema_arrow.equals(pa.schema([("samples", pa.list_(pa.int64()))]))
assert reader.num_row_groups == 1
group = reader.metadata.row_group(0)
assert (group.num_rows, group.num_columns) == (9, 1)
column = group.column(0)
assert column.path_in_schema == "samples.list.element"
assert column.physical_type == "INT64" and column.compression == "UNCOMPRESSED"
assert column.num_values == 13 and column.data_page_offset == 4
assert set(column.encodings) == {"RLE", "PLAIN"}
assert not column.has_dictionary_page
footer_size = int.from_bytes(payload[-8:-4], "little")
assert column.total_compressed_size == column.total_uncompressed_size == len(payload) - footer_size - 12
expected = [
    [1, None, -3], None, [], [4], [None], [2**42, -8], [], None, [-(2**63), 2**63 - 1]
]
assert reader.read(columns=["samples"]).to_pydict() == {"samples": expected}
for size in (1, 2, 4, 9):
    observed = [v for batch in reader.iter_batches(batch_size=size) for v in batch.column(0).to_pylist()]
    assert observed == expected
print(f"PyArrow {pa.__version__} read {len(payload)} bytes, 9 rows and 13 level pairs")
