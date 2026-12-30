"""Emit checksummed V2 input or verify the Rattle writer from stdin."""
import re
import sys
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

if pa.__version__ != "27.0.0":
    raise RuntimeError("Use pyarrow==27.0.0")

maximum = Decimal("9999999999999999.99")
values = [[maximum, None, Decimal("-1.25")], None, [], [Decimal("0.00")],
          [None], [-maximum, Decimal("-1.25")], [], None]
table = pa.table({"fees": pa.array(values, type=pa.list_(pa.decimal128(18, 2)))})
sink = pa.BufferOutputStream()
pq.write_table(table, sink, compression="snappy", use_dictionary=True,
               store_decimal_as_integer=True, data_page_version="2.0",
               max_rows_per_page=4, write_statistics=False, store_schema=False,
               write_page_checksum=True)
payload = sink.getvalue().to_pybytes()


def check(raw):
    reader = pq.ParquetFile(pa.BufferReader(raw), page_checksum_verification=True)
    assert reader.num_row_groups == 1
    meta = reader.metadata.row_group(0).column(0)
    assert meta.path_in_schema == "fees.list.element"
    assert meta.physical_type == "INT64" and meta.num_values == 11
    assert reader.read().equals(table)
    return meta


assert "RLE_DICTIONARY" in check(payload).encodings
if sys.argv[1:] == ["--emit"]:
    print("fn fees() -> Vec<u8> {\n    vec![")
    for i in range(0, len(payload), 16):
        print("        " + ", ".join(map(str, payload[i:i+16])) + ",")
    print("    ]\n}")
elif sys.argv[1:] == ["--check"]:
    line = input()
    assert line.startswith("fees ")
    encoded = bytes(map(int, line.split()[1:]))
    assert "PLAIN" in check(encoded).encodings
    print(f"fees: {len(encoded)} bytes, DECIMAL(18,2)")
else:
    source = Path(__file__).with_name("parquet_lists_decimal.rt").read_text()
    match = re.search(r"fn fees\(\).*?vec!\[([\d,\s]+)\]", source, re.S)
    assert match and bytes(map(int, re.findall(r"\d+", match[1]))) == payload
    print(f"fees: {len(payload)} bytes")
