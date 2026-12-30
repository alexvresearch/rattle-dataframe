# Filter rows with a bounded regular expression

Use [literal text predicates](../../docs/text.md) for a fixed substring.
For patterns such as `^North.*Pier$`, the optional `dataframe_regex` crate
builds a nullable mask for `RecordBatch::filter`. The crate is available
from this source checkout. It adds no dependency to the default DataFrame
target and has no registry release.

Run `sh examples/regex/run.sh` from the repository root with the usual
[DataFrame toolchain](../../docs/getting-started.md). The [example](main.rt)
compiles the pattern once and preserves the order and IDs of matching stations.
In a Bazel consumer, depend on `//dataframe_regex:dataframe_regex` alongside
`//:dataframe` in this workspace.

```rust
use dataframe_regex::Regex;
let route = Regex::compile("^North.*Pier$").unwrap();
let mask = route.mask(input.utf8("station").unwrap());
let result = input.filter(&mask).unwrap();
```

For a single reading, use `route.is_match("North 海 Pier")`. A null cell
gives a null predicate even if the pattern accepts the empty string.
The batch filter drops null predicates.

## Syntax

| Pattern | Meaning |
| --- | --- |
| `Bay` | Find this case-sensitive ASCII sequence anywhere. |
| `^A.` | Start with A followed by one Unicode scalar, including a newline. |
| `x*$` | Match any number of x characters at the absolute end, including none. This accepts every string. |
| `^ab*c$` | Match the entire string, such as ac, abc or abbc. |
| `^$` | Match only the empty string. |

A pattern is an optional leading `^`, a sequence of atoms, then an optional
trailing `$`. An atom is a dot or a printable ASCII literal, optionally
followed by one star. Space is printable. The empty pattern matches every
present string. Matching begins and ends at scalar boundaries. For example,
a precomposed é consumes one dot while an e followed by a combining acute
accent consumes two. There is no normalization. Dollar never matches before
a final newline.

## Limits and errors

- `Error::TooLong` takes precedence above 128 pattern bytes.
- `Error::TooManyStates` rejects the 65th atom. The matcher has one initial
  position and at most 64 atom positions. Anchors and stars use no extra
  positions.
- `Error::Syntax` rejects misplaced anchors, leading or doubled stars,
  non-ASCII literals, control bytes, parentheses, square or curly brackets,
  backslashes, plus, question mark and vertical bar. There are no escapes.
  To search for one of these characters literally, use `contains`.

The matcher advances all active prefixes together without backtracking.
It uses two reusable buffers of at most 64 entries per search. Work is
linear in UTF-8 bytes plus the number of scalars times the number of atoms.
A batch mask also stores one output per cell. The [reference semantics](../../dataframe_regex/specs/Lib.antt)
describe compilation and which prefixes accept at each scalar boundary.
The [test program](main.rt) independently enumerates possible partitions
of short strings, including empty pieces and multibyte characters.
