"""Generate a mixed, checksummed V2 fixture and verify the two writer files."""
import re
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

if pa.__version__ != "27.0.0":
    raise RuntimeError("Use pyarrow==27.0.0")

values = {
    "readings": pa.array([[1.25, None, -3.5], None, [], [0.0], [None], [2.5, -8.25], [], None],
                         type=pa.list_(pa.float64())),
    "labels": pa.array([["α", None, ""], None, [], ["lake"], [None], ["x", "雪"], [], None],
                       type=pa.list_(pa.string())),
}
out = pa.BufferOutputStream()
pq.write_table(pa.table(values), out, compression="NONE", use_dictionary=False,
               data_page_version="2.0", write_statistics=False, store_schema=False,
               row_group_size=8, max_rows_per_page=4, write_page_checksum=True)
payload = out.getvalue().to_pybytes()
if sys.argv[1:] == ["--emit"]:
    print("fn mixed() -> Vec<u8> {\n    vec![")
    for i in range(0, len(payload), 16):
        print("        " + ", ".join(map(str, payload[i:i+16])) + ",")
    print("    ]\n}")
elif sys.argv[1:] == ["--check"]:
    for name, column in values.items():
        line = input()
        assert line.startswith(name + " ")
        raw = bytes(map(int, line.split()[1:]))
        reader = pq.ParquetFile(pa.BufferReader(raw))
        assert reader.num_row_groups == 1
        meta = reader.metadata.row_group(0).column(0)
        assert meta.path_in_schema == name + ".list.element"
        assert meta.num_values == 11
        assert reader.read().equals(pa.table({name: column}))
        print(f"{name}: {len(raw)} bytes, {meta.num_values} pairs")
else:
    source = Path(__file__).with_name("parquet_lists_typed.rt").read_text()
    match = re.search(r"fn mixed\(\).*?vec!\[([\d,\s]+)\]", source, re.S)
    assert match and bytes(map(int, re.findall(r"\d+", match[1]))) == payload
    print(f"mixed: {len(payload)} bytes")
