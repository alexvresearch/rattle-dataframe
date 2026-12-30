# JSON Lines

[User guide](README.md) · [JSON Lines reference](../API.md#json-lines) · [File queries](scans.md)

Use [JSON Lines](https://jsonlines.org/) for a sequence of records with
one JSON object on each line. The reader uses a declared schema, so
it can start work with the first record. Object fields can appear in
any order.

## Read and write a batch

```rust
use dataframe::Scan;
use dataframe::jsonl::{JsonType, write_batch};

let schema = [("route", JsonType::Utf8), ("delay_s", JsonType::Int64)];
let mut input = &br#"{"delay_s":12,"route":"A"}
{"route":"B"}
{"delay_s":null,"route":"C"}"#[..];
let batches = Scan::new().collect_jsonl(&mut input, &schema, 2).unwrap();
assert_eq!(batches.len(), 2);
assert_eq!(batches[0].int64("delay_s").unwrap(), &[Some(12), None]);
assert_eq!(batches[1].int64("delay_s").unwrap(), &[None]);

let mut output = Vec::new();
write_batch(&mut output, &batches[1]).unwrap();
assert_eq!(output, b"{\"route\":\"C\",\"delay_s\":null}\n");
```

An omitted field and an explicit `null` both produce a null cell. An
empty string stays empty. A present value of the wrong type is an error.
Unknown or duplicate fields fail the record. Include every input field
in the schema even if a later projection will drop it.

## Read and write nullable integer lists

On unreleased main, use `jsonl::read_i64_lists` for a byte slice of
one-field objects. Supply the field name, the maximum number of rows
and the maximum total number of items. Each object may omit the field.
An omitted field and an explicit `null` both give a null list. An empty
array gives a present list with no items. A null inside an array occupies
one item position and counts toward the item limit.

```rust
use dataframe::jsonl::{read_i64_lists, write_i64_lists};

let input = b"{}\n{\"items\":[]}\n{\"items\":[7,null]}\n";
let lists = read_i64_lists(input, "items", 3, 2).unwrap();
let level = &lists.levels()[0];
assert_eq!(level.range(0), Ok(None));
assert_eq!(level.range(1), Ok(Some((0, 0))));
assert_eq!(level.range(2), Ok(Some((0, 2))));
let output = write_i64_lists("items", &lists, 128).unwrap();
assert_eq!(output.as_slice(), &b"{\"items\":null}\n{\"items\":[]}\n{\"items\":[7,null]}\n"[..]);
```

The result is a standalone `NestedColumn` with one list level and a
nullable `Int64` child. Extra fields, duplicate names and nested arrays
are rejected. The writer spells out null fields and counts the trailing
line feed of each record toward its byte limit. Both operations keep the
1 MiB line limit. `ListError::Rows`, `Items` and `Bytes` report the first
line over budget. Lines start at one and array indices at zero.

An [Arrow list](../API.md#reading-a-list-column) can hide stored children
under a null parent. JSON null cannot carry those values. In that case
`write_i64_lists` returns `ListError::Masked { line }` so the caller can
decide how to handle the hidden data. The [cross-format test](../tests/list_ipc.rt)
checks that case and a lossless round trip for representable lists.

## Locate a conversion error

```rust
use dataframe::jsonl::{self, Error, JsonType};

let mut input = &br#"{"delay_s":12}
{"delay_s":"late"}"#[..];
let mut delivered = 0;
let result = jsonl::visit_batches(&mut input, &[("delay_s", JsonType::Int64)], 1, |batch| {
    delivered += batch.len();
    true
});
assert_eq!(delivered, 1);
assert_eq!(result, Err(Error::Conversion { line: 2, field: "delay_s".into() }));
```

A visitor can stop after a complete batch. Records in that batch have
already been parsed. A later syntax error leaves earlier callbacks in
effect. The reader can buffer bytes past a stopping point, so use one
visitor for a continuous stream.

## Track delays by route

Run the [transit example](../examples/delays.rt) on the six sample arrivals.
It reads two records per batch, fills missing observations from estimates
and drops rows with neither value. It labels the source, keeps a separate
history for each route and direction and writes one JSON object per result.

```sh
./run examples/delays.rt < examples/arrivals.jsonl
```

The eastbound A records occur in three different batches.

| Input row | Source | Delay (s) | Previous (s) | Last three mean (s) |
| ---: | --- | ---: | ---: | ---: |
| 1 | actual | 60 | null | 60 |
| 3 | estimate | 180 | 60 | 120 |
| 6 | actual | 120 | 180 | 120 |

The westbound A observation has a separate history. It never enters
the eastbound mean. See [grouped windows](windows.md) for how input
order and filters affect the calculation.
