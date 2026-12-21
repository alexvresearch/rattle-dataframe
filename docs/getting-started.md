# Getting started

[DataFrames for Rattle](README.md) · [API reference](../API.md#rows)

## Run the first query

Start Docker with support for Linux x86-64 and AVX2. The [runner](../run)
downloads a pinned [Rattle toolchain](https://github.com/rattle-tools/rattle-toolchain)
on first use. It compiles and runs the program inside a container.

```sh
git clone https://github.com/alexvresearch/rattle-dataframe.git
cd rattle-dataframe
./run
```

The [temperature example](../examples/quickstart.rt) groups six readings by city
and computes the minimum, maximum and mean. The rows come back in city order.

```text
city  min  max  mean
Bern   14   16    15
Lima   19   22  20.5
Oslo    8   12    10
```

## Run a guide example

Save this program as `query.rt` in the repository root.

```rust
#![dialect(Rust)]

use dataframe::DataFrame;

fn main() {
    let readings = DataFrame::new(vec![("Bern", 14), ("Lima", 22), ("Oslo", 12)]);
    let warm = readings.filter(|row| row.1 >= 14);
    assert_eq!(warm.rows(), &[("Bern", 14), ("Lima", 22)]);
}
```

```sh
./run query.rt
```

A successful assertion produces no output. To try an example from the
[guides](README.md#user-guide) or the [API reference](../API.md), replace the
body of `main` with the code in that example. Keep the import at the top.

## Add the library to a Rattle project

Clone `rattle-dataframe` beside your project. In the project's `MODULE.bazel`,
declare the dependency and point it at that checkout.

```starlark
bazel_dep(name = "rattle_dataframe")
local_path_override(
    module_name = "rattle_dataframe",
    path = "../rattle-dataframe",
)
```

In the target's `BUILD.bazel`, add `"@rattle_dataframe//:dataframe"` to
`deps` alongside `"@rattle//library/std"`. Import `dataframe::DataFrame` as in
the example above. The [library target](../BUILD.bazel) includes its
[AnTT specifications](../specs/Lib.antt).

## Next steps

Try [reading CSV](csv.md) for data from a file, or [querying rows](queries.md)
to work with data already in memory.
