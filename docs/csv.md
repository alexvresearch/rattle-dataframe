# Reading and writing CSV

[DataFrames for Rattle](README.md) · [API reference](../API.md#csv)

Use `csv::parse` when the header determines which fields you need.
Use `csv::parse_with` when you know the order and types of the fields.
Both readers take UTF-8 text and treat the first record as the header.
The text and streaming readers skip one UTF-8 byte order mark at the
start of a file. A second mark, or one inside a quoted field, is data.
The writer quotes a first column name that starts with U+FEFF so the
name survives a round trip.

## Select fields by name

A station name may contain a comma, and a blank reading means the station
sent no measurement. Keep missing readings distinct from a measurement of zero.

```rust
use dataframe::csv;

let text = "station,mm\n\"Pier, north\",4\nHill,\nPark,0\n";
let table = csv::parse(text).unwrap();
let station = table.column_index("station").unwrap();
let mm = table.column_index("mm").unwrap();

let rain = table.rows.try_select(|row| {
    let reading = if row[mm].is_empty() {
        None
    } else {
        Some(row[mm].parse::<i64>().map_err(|_| "mm")?)
    };
    Ok::<_, &str>((row[station].clone(), reading))
}).unwrap();
assert_eq!(rain.rows()[0].0, "Pier, north");
assert_eq!(rain.rows()[1].1, None);
assert_eq!(rain.rows()[2].1, Some(0));
```

The string reader preserves whitespace. If the source permits surrounding
spaces in numeric fields, call `trim()` before parsing them.

## Build typed rows directly

This input has a fixed layout of station ID followed by millimetres.
The converter borrows the fields of each record, so the resulting table
only needs to store the parsed integers.

```rust
use dataframe::csv;

let text = "station,mm\n3,7\n1,4\n3,2\n";
let readings = csv::parse_with(text, |fields| {
    let [id, rain] = fields else { return Err("expected two fields"); };
    let id = id.parse::<i64>().map_err(|_| "station")?;
    let rain = rain.parse::<i64>().map_err(|_| "mm")?;
    Ok((id, rain))
}).unwrap();

let totals = readings.group_sum_i64(|r| r.0, |r| r.1).unwrap();
assert_eq!(totals.rows(), &[(1, 4), (3, 9)]);
```

The parser checks each record's width against the header. The converter
assigns meaning to each position. If a producer can reorder columns, look
up the header names first as in the previous example.

## Locate a conversion error

`ReadError::Conversion` reports the first failed record and your converter's
error. The header is record 1. A quoted field that spans several lines
still belongs to a single record.

```rust
use dataframe::csv::{parse_with, ReadError};

let result = parse_with("mm\n4\nunknown\n9\n", |fields| {
    fields[0].parse::<i64>().map_err(|_| "expected millimetres")
});
assert_eq!(result.unwrap_err(), ReadError::Conversion {
    record: 3, error: "expected millimetres",
});
```

A malformed quote, duplicate column name or inconsistent width gives
`ReadError::Csv`. See the [CSV errors](../API.md#string-tables).

## Write records

`CsvTable::to_csv` quotes commas, quotes and embedded line breaks. It checks
the header and row widths before returning a string.

```rust
use dataframe::csv::CsvTable;

let report = CsvTable {
    columns: vec!["station".to_string(), "mm".to_string()],
    rows: DataFrame::new(vec![vec!["Pier, north".to_string(), "4".to_string()]]),
};
assert_eq!(report.to_csv().unwrap(), "station,mm\n\"Pier, north\",4\n");
```

The [summary program](../examples/summarize.rt) reads CSV from standard input
and writes the count, sum and mean for each group.

```sh
./run examples/summarize.rt < examples/data.csv
```

For larger files, [read typed CSV blocks](reading.md#stop-after-the-first-csv-block)
from a file handle or standard input. Return `false` to stop early.

[Continue to Querying rows](queries.md)
