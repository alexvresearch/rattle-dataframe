# Project history

[DataFrames for Rattle](README.md) · [Roadmap](../ROADMAP.md) · [Commit history](https://github.com/alexvresearch/rattle-dataframe/commits/main/)

## 0.4 release

All eight crates gained package manifests. Five inner crates
[changed names](../CHANGELOG.md#040). The public import stayed `dataframe`.

## 0.3 release

Every public function got a [proved contract](../API.md#proofs) for what it
returns. The text and codec code moved to its own crates, `texts` and
`codecs`, and the joins, reports, windows and file readers were rewritten
around their specifications.

## 0.2 release

Every file moved from the Rust dialect to plain Rattle, and the source was
split into [proved crates](../API.md#proofs) for typed rows, dates and the
LZ4 and Zstandard codecs.

The [native Zstandard codec](https://github.com/alexvresearch/rattle-dataframe/commit/94251310cb9fe063d324c291909ca5e3c65eb19c)
supports [Arrow IPC and Parquet](https://github.com/alexvresearch/rattle-dataframe/commit/be5414b7410eca3f7e9b23ce7daa342cc96ec298).
The [taxi report](../benches/fieldwork.md) now reads the original files.
The [million-row comparison](../benches/paths.md) measures the changes
to [aligned joins](https://github.com/alexvresearch/rattle-dataframe/commit/fffb79288882dbc9b25482e6b0cff0ba82346a58),
[nullable conversion](https://github.com/alexvresearch/rattle-dataframe/commit/95dddfccc79ba6f9a8b27fc815de4881ccf47030)
and [checked arithmetic](https://github.com/alexvresearch/rattle-dataframe/commit/41cd03df87edbdbcca35bf173fc0b0a9dc4362f8).

## 0.1 release

The [consumer build](https://github.com/alexvresearch/rattle-dataframe/commit/f4b5ef9185cbcd2d81a679482236283233ae4a2f)
checks the public Bazel dependency from a second project. The
[CSV report fix](https://github.com/alexvresearch/rattle-dataframe/commit/08cfaa84f01660dbe47a51977a32f3ab42660333)
keeps invalid plans from consuming input.
[Dense filters](https://github.com/alexvresearch/rattle-dataframe/commit/9c3c5124165dbdb99fcd1b7c5790ff7f9f3fad40)
reuse owned scan buffers. The [public data reports](https://github.com/alexvresearch/rattle-dataframe/commit/5258752044f3f4b6ddc8d803dc8d1a4b764cbb93)
have [timings and memory measurements](../benches/fieldwork.md)
against pandas and Polars. See the [changelog](../CHANGELOG.md)
for the release scope.

## 21 December 2026

| Milestone | What changed |
| --- | --- |
| Typed tables | [DataFrame and left joins](https://github.com/alexvresearch/rattle-dataframe/commit/c8c3997854bf78aba3894b402e9237d2c6b63a2a) introduced typed rows and checked lookup joins. [Stable partitions](https://github.com/alexvresearch/rattle-dataframe/commit/06f7e98d21fcc97182077b2161cad9eb515983ed) separate rows by key membership. |
| Data analysis | [Pivot tables](https://github.com/alexvresearch/rattle-dataframe/commit/d81f4d6da6ab6f4591284544d0a312f26a50de23), [grouped summaries](https://github.com/alexvresearch/rattle-dataframe/commit/4a1619c9858851601a7570908af865befa9ad4da), [CSV I/O](https://github.com/alexvresearch/rattle-dataframe/commit/fc9c3b7bed882015391b41ccb9423ccc510b645e) and [rolling windows](https://github.com/alexvresearch/rattle-dataframe/commit/c03122aa10d087ae42cb677358c79a0b8f6ce4ce) added reshaping, aggregation and time-ordered calculations. |
| Query execution | [Lazy pipelines](https://github.com/alexvresearch/rattle-dataframe/commit/190ccbfaa13497c1260e87ddc9ab042e263641fe) defer work until collection or reduction. [Typed CSV parsing](https://github.com/alexvresearch/rattle-dataframe/commit/a717a879ec9c526371b00f6c2b865f6d0f2a9665) converts each record as it is read. [Fused filtering](https://github.com/alexvresearch/rattle-dataframe/commit/aa6bddf5fdf7ed66401b86418bc57f398a1b54bc) projects matching rows in a single pass. |
| Time series | [As-of joins](https://github.com/alexvresearch/rattle-dataframe/commit/d0d5dca6d0d584272cb9ef2efc227f5ffd7b4137) align sorted observations. [Fixed-width buckets](https://github.com/alexvresearch/rattle-dataframe/commit/42cf6f532b7d0ee06c3255ac4dc6a90029846d80) summarize intervals. |
| Columnar files | [Nullable record batches](https://github.com/alexvresearch/rattle-dataframe/commit/5de40db09a085399dfc69b5d52f38584dd79ef6a) established the shared representation for [Arrow IPC](https://github.com/alexvresearch/rattle-dataframe/commit/b12a3e6d5f44260eef6936b13a2eff0763dc3521) and [Parquet](https://github.com/alexvresearch/rattle-dataframe/commit/3649e1083aec56715531fd377fdce8fe34c3aaaf). |
| Joins and statistics | [Many-to-many joins](https://github.com/alexvresearch/rattle-dataframe/commit/b50ec32f309dfb31621b650de594675ad1428073) preserve every matching pair. [Quantiles](https://github.com/alexvresearch/rattle-dataframe/commit/e743a39e8356cd5cf70530f739949d39cc9ebcd4) support several probabilities per sort. |
| Licensing | The project adopted the [Apache License 2.0](https://github.com/alexvresearch/rattle-dataframe/commit/4d5da3ee82212ec9381bdf482eada962336dc747). |
| Row and file contracts | AnTT checks [ordered projections](https://github.com/alexvresearch/rattle-dataframe/commit/6a7c3ceed68a88facb98be474c4e4529e61756ec), [clamped slices](https://github.com/alexvresearch/rattle-dataframe/commit/0e223787a4a624d6086df006deba336c673b5408) and [byte ranges in the Arrow and Parquet readers](https://github.com/alexvresearch/rattle-dataframe/commit/edc57dcf707b7b6fd8c2b97e9d5fa4a00a79ab57). |
| Parquet pages | [Data Page V2 and CRC32](https://github.com/alexvresearch/rattle-dataframe/commit/2a2e968c788e2c5fa24529e6a279cbcaad8636b0) added a second page layout and optional integrity checks. |
| Window contracts | [Cumulative sum and rolling window proofs](https://github.com/alexvresearch/rattle-dataframe/commit/a28d740dc560de5297e1e8e1a00559b9927669bb) cover prefix totals, alignment and zero-width errors. |
| Arrow dictionaries | The [IPC reader](https://github.com/alexvresearch/rattle-dataframe/commit/928ffeec710cf048c682df5cc611ba111e0203be) decodes dictionary values, deltas and stream replacements. |
| Filter contracts | [Stable filtering](https://github.com/alexvresearch/rattle-dataframe/commit/228d48047ee50af7b8495cbb29b393dff1bcbaa3) preserves the order of matching rows. See the [checked properties](../API.md#proofs). |
| Compression | [Arrow IPC](https://github.com/alexvresearch/rattle-dataframe/commit/557f8cf0427c0ff6bf7cbd7f3d122471fab4eee4) supports LZ4 frames and [Parquet](https://github.com/alexvresearch/rattle-dataframe/commit/deff924e1b985be796fb7bf95cd923f111d25139) supports raw LZ4 blocks. |
| Column types | [Int32, Float32 and Binary](https://github.com/alexvresearch/rattle-dataframe/commit/24c644df2280a527ccc8d8bf063f6ede00584ed0) preserve numeric widths and arbitrary bytes. The library also gained [32-bit summaries](https://github.com/alexvresearch/rattle-dataframe/commit/fe26595bcdb48ed751fef1d221bed8e8b92f92ea) and [Int32 row group pruning](https://github.com/alexvresearch/rattle-dataframe/commit/b1024dfb981b85bfb272227c1242403a43e1079c). |
| Selection and file reads | [Stable top and bottom rows](https://github.com/alexvresearch/rattle-dataframe/commit/bf50750173de42d08216c3f00ce6bbc067843cd2) avoid sorting the whole table. [Parquet projection](https://github.com/alexvresearch/rattle-dataframe/commit/e21ec7f9610cf731d3edd366a4ef9d6802ca40fc) decodes only the requested columns. |
| Row alignment | [Ranks, frequencies and duplicate flags](https://github.com/alexvresearch/rattle-dataframe/commit/52a6686e8a7dcae3c5174a5d896b937a98b80d14) summarize keys. [Offsets and transforms](https://github.com/alexvresearch/rattle-dataframe/commit/cd6f4a3bc17168b1c2c15a62058c4c1c0b8ace0f) retain the original row positions within interleaved groups. |
| Batch operations | [Editing and concatenation](https://github.com/alexvresearch/rattle-dataframe/commit/925c64279996de37ceb1b0ca9c281a0f76274cf1) combine record batches. [Null masks and fills](https://github.com/alexvresearch/rattle-dataframe/commit/5a91a0c08e20705ddfce59c377d691918b39dbb9) handle missing observations. |
| Statistical analysis | [Table and group statistics](https://github.com/alexvresearch/rattle-dataframe/commit/b532569e2b8bc1ef899572faee1fc6142a542cac) add variance, standard deviation, covariance and Pearson correlation. |
| Query benchmarks | [Top-k and Parquet workloads](https://github.com/alexvresearch/rattle-dataframe/commit/0099e9d41b9423b55a6e2d735e9980df5eb61906) compare identical results across Rattle, pandas and Polars. |
| Named columns | [Checked arithmetic and casts](https://github.com/alexvresearch/rattle-dataframe/commit/710e1d23e376a25c90dce57b0f75c95513ec17ab) produce nullable columns for filters and [grouped sums and means](https://github.com/alexvresearch/rattle-dataframe/commit/c3110270b500b0916fa827e90567dccdc681df7e). |
| Bounded reads | Visitors deliver [CSV blocks](https://github.com/alexvresearch/rattle-dataframe/commit/82a2f07e5933fa2f7dec357fc4bcece36654b338), [Arrow batches](https://github.com/alexvresearch/rattle-dataframe/commit/a167ef1daf7154b7ce3a46f0ed16f98673516578) and [Parquet row groups](https://github.com/alexvresearch/rattle-dataframe/commit/fdf8452b91f28b1490029d84c1c87f5ce98fb50c). Callers can stop after any batch. |
| Dates and timestamps | [ISO parsing](https://github.com/alexvresearch/rattle-dataframe/commit/44873ab2804fb7c7954c6d037179ba80fe4d7b87), [temporal columns and file annotations](https://github.com/alexvresearch/rattle-dataframe/commit/5266af22eb321c6e2edc4a28b63562dd204a0959) and [calendar expressions](https://github.com/alexvresearch/rattle-dataframe/commit/9a981c849b2cb2270c38637c387b476765d7b4a5) support monthly reports. |
| Scan performance | [CSV buffer reuse](https://github.com/alexvresearch/rattle-dataframe/commit/4f3af3900729b51e91cdef8e217befb63bbc6c2f) and [preallocated filter results](https://github.com/alexvresearch/rattle-dataframe/commit/35b3eeca9417900ed715ebaac635678f0d182116) reduce allocation in batch queries. |
| Text and categories | [Unicode string operations](https://github.com/alexvresearch/rattle-dataframe/commit/61505c16cf519fc39b27c6a21f97d363e86f5a2d) work on text and [dictionary labels](https://github.com/alexvresearch/rattle-dataframe/commit/a749d54d650f619ba526bac71a0df05cfb6e8f2b). |
| Lazy file queries | [Parquet plans](https://github.com/alexvresearch/rattle-dataframe/commit/6be8c72d204a29f2c6fa7796edc4de51d2fbc0c3) select columns and prune row groups. [CSV and Arrow scans](https://github.com/alexvresearch/rattle-dataframe/commit/b0f27f7ba82c589954544e962dcd1fe671b09db2) share the same query operations. |
| Grouped reports | [Multiple reductions](https://github.com/alexvresearch/rattle-dataframe/commit/b3cb47d8f87b5f626fd9dd04df87b7989d02c103) share one pass across batches. [Grouped scans](https://github.com/alexvresearch/rattle-dataframe/commit/fc9da354406410c18790f48966ee5e101cdb96fa) produce one report from a file. |
| Column selection | [Selectors](https://github.com/alexvresearch/rattle-dataframe/commit/175bd3f3597d52d19d2ae49eb3c41e5f33639c12) combine type and name rules. [Conditions](https://github.com/alexvresearch/rattle-dataframe/commit/760dc085ac522368beab7793d540fd5ff02c1df3) fill gaps or choose between same-typed expressions. |
| JSON Lines | The [reader](https://github.com/alexvresearch/rattle-dataframe/commit/2c1bd013a1e8be3031dbd381fae39127c82bb6d9), [writer](https://github.com/alexvresearch/rattle-dataframe/commit/3ea64a11ed89336c71b2fb8b2afaf28a61b7283d) and [file queries](https://github.com/alexvresearch/rattle-dataframe/commit/a39e71f6f1844171b807f402da2da69208f76bf3) work with flat objects. |
| Grouped windows | [Window state](https://github.com/alexvresearch/rattle-dataframe/commit/b9913cede8f19e9c41c73f8087b982888ee373cf) carries lag, cumulative sums and rolling means across file batches. [Floating-point residuals](https://github.com/alexvresearch/rattle-dataframe/commit/ee2c368020dec251018a5a7888f78ec30d7addf6) preserve small readings after larger ones leave a frame. |
| Query performance | [String expressions](https://github.com/alexvresearch/rattle-dataframe/commit/4cadcb1607a671043aaf9a3a056656aa81f394e2) combine consecutive edits and predicates. [Composite key lookup](https://github.com/alexvresearch/rattle-dataframe/commit/35d8b0aea6d21407548ef26cb75cdb6c5faec1a0) uses a hash index. |
| Named joins | [Six join kinds](https://github.com/alexvresearch/rattle-dataframe/commit/f6442bb24983a3bccc4e36a8c3bdc2af95a9dfde) support nullable composite keys. [Consuming joins](https://github.com/alexvresearch/rattle-dataframe/commit/db1b7e131a6b0fda19667ac28da9167c41984cd7) can move columns in output order. |
| Multiple files | [Schema alignment](https://github.com/alexvresearch/rattle-dataframe/commit/c8b70144e842af40c8110c6faa9e6fdab0ba6c83) fills missing fields. [Ordered scans](https://github.com/alexvresearch/rattle-dataframe/commit/77166921b995ccffe00085aec252ef33da743c85) carry a single query across inputs. |
| Time windows | [Grouped trailing windows and resampling](https://github.com/alexvresearch/rattle-dataframe/commit/76d170676a87d5aa5ffaab913415d3550cb76467) support irregular timestamps. [File queries](https://github.com/alexvresearch/rattle-dataframe/commit/cbc7a7f739f8f36d85a46a309590bddc07b9fe53) carry the same state across batches. |
| Columnar reads | [Parquet decoding](https://github.com/alexvresearch/rattle-dataframe/commit/911bae684201b5f22443ca927e6800f3432812da) skips per-row definition levels on dense pages. [Compact Arrow streams](https://github.com/alexvresearch/rattle-dataframe/commit/27b1719c422f1ac6fe5fc09786144c94b8bdd540) retain signed integer buffers and validity maps. |
| File joins | [Reusable indexes](https://github.com/alexvresearch/rattle-dataframe/commit/6fe3e09d8a2173b9f4c8d72eb8f5861bd3fba56d) and [scan joins](https://github.com/alexvresearch/rattle-dataframe/commit/7eb8c1dd360e31b828de792e7c8ebcf314cc2e2b) apply a single row cap across batches. [Join views](https://github.com/alexvresearch/rattle-dataframe/commit/ef7988abe48e16ac41d5a448ae8caeaaad10f195) can borrow aligned inputs. |
| As-of joins | [Per-key matching](https://github.com/alexvresearch/rattle-dataframe/commit/a82558d29e1d6f320f356294f7101e7cb47e24d7) supports all three directions. [File queries](https://github.com/alexvresearch/rattle-dataframe/commit/679cc6621ca637befb3fdf5c05b384bb644e0122) preserve each cursor across batches. [Ordered backward joins](https://github.com/alexvresearch/rattle-dataframe/commit/6255658ca178d8b49b470324802ec3d7e1220b69) can use a single pass. |
| Compact storage | [Fixed-width columns](https://github.com/alexvresearch/rattle-dataframe/commit/3cb3c72ca1fb380ade8cf77b49027247efb59941) retain their validity maps through [Arrow IPC](https://github.com/alexvresearch/rattle-dataframe/commit/f11733219db194d2d029b5ddf37218ba50fed2ab), [Parquet](https://github.com/alexvresearch/rattle-dataframe/commit/92731a11de3abaf11145ca3aae42ac448039cc7e) and [checked expressions](https://github.com/alexvresearch/rattle-dataframe/commit/eb7f4e60efcd1fb40ef8a488c8713c2ef4f278b9). [Reusable buffers](https://github.com/alexvresearch/rattle-dataframe/commit/8d48f005c95a967d5469c673987e3b194e0b863e) support repeated reads and conversions. |
| CSV input | [UTF-8 byte order marks](https://github.com/alexvresearch/rattle-dataframe/commit/ad07c4076e3696b347d117e3ae3ef2d7a4fe3768) are recognized across read boundaries. Quoting preserves a literal mark at the start of a column name. |
| Performance | [Two input sizes](https://github.com/alexvresearch/rattle-dataframe/commit/51cb462f3842563120d870eca286982b460b6ab1) compare file joins, time matching and nullable storage. The [benchmark report](../benches/indices.md) separates fresh allocations, reused buffers and borrowed views. |

### Compatibility notes

- Exhaustive matches on `ScanError` need `Join` and `AsOf`. `JoinError` adds `UnsupportedKind` for index operations that cannot emit unmatched right rows. Existing eager joins still support all six kinds.

- Exhaustive matches on `ScanError` need `File`, `Open`, `Schema` and `TimeWindow`. Multi-file source indices start at zero.

- Exhaustive matches on `ScanError` need `Window` and `JsonLines`. Both carry the underlying error.
- Exhaustive matches on `Column` and `BatchError` need `Categorical` and `TooManyCategories` respectively. Files preserve the labels of categorical columns as `Utf8`. Category codes stay local to each dictionary.
- Exhaustive matches on `Column` now need `Date32` and `Timestamp`. Timestamp units and zones must agree when combining batches. Parquet rejects second precision.
- `BatchError` adds `SumOverflow` for named integer sums. `arrow::Error` and `parquet::Error` add `Io` for reader failures.
- Exhaustive matches on `BatchError` need `SchemaMismatch` and `IndexOutOfBounds` for the batch editing methods.
- Exhaustive matches on `Column` now need arms for `Int32`, `Float32` and `Binary`. Matches on `parquet::Compression` need `Lz4Raw`.
- The default writers still produce uncompressed Arrow buffers and uncompressed Parquet V1 pages without checksums. See [file options](columnar.md).
