# Two reports from public data

Run these commands at the repository root. The preparation step uses
`curl` and a SHA-256 utility. The two reports read files under
`/data` through a read-only mount and write one JSON object per group.

```sh
sh examples/fieldwork/prepare.sh
./run --data .work/fieldwork examples/fieldwork/penguins.rt
./run --data .work/fieldwork examples/fieldwork/trips.rt
```

## How many birds were weighed?

[penguins.rt](penguins.rt) reads the [Palmer Penguins](https://allisonhorst.github.io/palmerpenguins/)
CSV from Allison Horst, Alison Hill and Kristen Gorman. It locates fields
by name, maps `NA` and empty weights to null, then reports counts,
minimum, mean and maximum mass by species and island.

Of the 52 Adelie penguins on Torgersen, 51 have measurements. The
mean uses those 51. All 52 contribute to the group size. Across five
groups, 342 of 344 birds have measurements.

## Where did trips begin?

[trips.rt](trips.rt) reads the [NYC Taxi and Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)
green taxi records for January and February 2024. It selects three
columns, filters for positive distance, joins pickup locations to the
zone directory and aggregates across both months. Duplicate location
IDs cause an error. An unknown ID survives the left join as a null
borough. The literal labels `Unknown` and `N/A` remain separate.

The input has 110,128 rows and the report covers 104,412 trips.
`reported` counts rows with a passenger count, including zero. The
mean and maximum use the recorded distances without trimming outliers.
The Bronx group includes a 154,650.47-mile entry among 1,156 records.
Its mean of 419.56 miles is a reason to inspect the data before using it
as a typical trip distance.

## Export pickup hours

[pickups.rt](pickups.rt) reads only the pickup timestamp column. It emits
one integer per line in file order, January then February. Hour 0 starts
at midnight on January 1, 2024. Hour 1439 ends at midnight on March 1.
Missing timestamps and pickups outside those two months are skipped.
The pinned inputs contain two out-of-window pickups and no missing
timestamps. This export keeps 110,126 records. It includes trips of zero
distance because it counts pickups, unlike the distance report above.

```sh
./run --data .work/fieldwork examples/fieldwork/pickups.rt > .work/pickup-hours.txt
```

## Reproduce the inputs

[prepare.sh](prepare.sh) downloads four files and checks their
[SHA-256 digests](SHA256SUMS). If a publisher replaces a file, the
check fails. The native Parquet reader decodes the original Zstandard
pages directly. The two input files retain their original row groups
and timestamp metadata. No input data is included in the repository.

Run `./run benchmark --fieldwork --rounds 5` to compare both reports
with pandas and Polars on the same inputs. The [driver](../../benches/fieldwork.py)
checks every group against a reference calculation on the original files.
See [Arrow and Parquet](../../docs/columnar.md) for the supported file formats.
