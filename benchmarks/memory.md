# Runtime memory

[Benchmark index](README.md) · [Measurements](memory.csv) · [Driver](memory.py) · [Runner](memory.sh)

On Linux x86-64 Docker under Rosetta, the same Rattle reports used
about **240 MiB less peak process memory** with a 16 MiB generic table
limit. Each cell gives the median and range of six fresh processes,
in MiB, through the first serialized result.

| Report | Compiler default, 256 MiB | Runner default, 16 MiB |
| --- | ---: | ---: |
| Penguins, 344 rows | 259.158 (259.133–259.160) | 19.156 (19.156–19.160) |
| Taxi trips, 110,128 rows | 264.127 (264.121–264.129) | 24.125 (24.121–24.129) |

An idle executable showed a 256 MiB writable mapping resident before it
read any input. Rattle reserves space for [generic type tables](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/backend/abi/tables/README.md).
The paired builds differ only in `--table-space`. All returned groups
were compared across runs. The similar reduction on both datasets is
consistent with a fixed runtime cost. Resident memory includes the
runtime, input, intermediate arrays and results. A system with different
memory mapping behavior may show a smaller difference.

## Reproduce

These results use [runner revision 69700a0](https://github.com/alexvresearch/rattle-dataframe/tree/69700a01de41510ff843e3aec992cc3fde18f4af)
on an Apple M4 Pro with one logical CPU, `-O3`, and the [original Snappy
comparison inputs](fieldwork.md). The driver alternates the build order
and reads Linux `VmHWM` while each process waits for a second query.
Running this on a later checkout measures its current reports.

```sh
sh examples/fieldwork/prepare.sh
sh benchmarks/memory.sh
```

For applications with many generic types, see [runtime memory](../docs/getting-started.md#runtime-memory)
before reducing the limit. Exceeding the limit can terminate the process.
