"""Re-encode the entire monthly tables, preserving all fields and row order."""
from pathlib import Path
import pyarrow.parquet as pq

for month in ("01", "02"):
    source = Path(f"/data/green_tripdata_2024-{month}.parquet")
    target = source.with_suffix(".snappy.parquet")
    table = pq.read_table(source)
    pq.write_table(table, target, compression="snappy", row_group_size=8192)
    if not table.equals(pq.read_table(target), check_metadata=True):
        raise ValueError(f"Parquet round trip changed {source.name}")
    print(f"{target.name}: {table.num_rows} rows, {table.num_columns} columns")
