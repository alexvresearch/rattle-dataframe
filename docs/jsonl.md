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
