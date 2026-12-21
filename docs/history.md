# Project history

[DataFrames for Rattle](README.md) · [Roadmap](../ROADMAP.md) · [Commit history](https://github.com/alexvresearch/rattle-dataframe/commits/main/)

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

### Compatibility notes

- Exhaustive matches on `Column` now need arms for `Int32`, `Float32` and `Binary`. Matches on `parquet::Compression` need `Lz4Raw`.
- The default writers still produce uncompressed Arrow buffers and uncompressed Parquet V1 pages without checksums. See [file options](columnar.md).
