# Higher repeat time than pandas

[Benchmarks](README.md) · [Latest comparisons and analysis](paths.md)

Each row compares the two repeat time medians in one saved run, in milliseconds.
A higher Rattle median appears even if the sample ranges overlap.
The last column compares those ranges. It is not a significance test.

Runs cover different revisions. They include historical baselines, full-read
controls, and earlier implementations such as `rattle_old`. First-block
reads are excluded because they return fewer rows. Files link to the
complete measurements. Runs without the selected metric are omitted.
Run `python3 benchmarks/audit.py --metric repeat` to regenerate.

| Run | Rows | Query | Path | Rattle | pandas | Overlap |
| --- | ---: | --- | --- | ---: | ---: | --- |
| [baseline.json](baseline.json) | 100,000 | `group_sum` | `rattle` | 1.646 | 1.097 | no |
| [baseline.json](baseline.json) | 100,000 | `csv_group_sum` | `rattle` | 7.446 | 6.050 | yes |
| [baseline.json](baseline.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.139 | 2.861 | no |
| [baseline.json](baseline.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 2.922 | 2.861 | yes |
| [baseline.json](baseline.json) | 1,000,000 | `group_sum` | `rattle` | 16.333 | 8.237 | no |
| [baseline.json](baseline.json) | 1,000,000 | `csv_group_sum` | `rattle` | 74.024 | 39.841 | no |
| [before-transforms.json](before-transforms.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.398 | 2.899 | yes |
| [before-transforms.json](before-transforms.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.172 | 2.899 | yes |
| [collisions.json](collisions.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.412 | 2.834 | no |
| [collisions.json](collisions.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.215 | 2.834 | yes |
| [collisions.json](collisions.json) | 1,000,000 | `group_sum` | `rattle_generic` | 9.561 | 7.451 | no |
| [dense.json](dense.json) | 1,000,000 | `group_sum` | `rattle_generic` | 8.807 | 7.195 | no |
| [indices-1m.json](indices-1m.json) | 1,000,000 | `packed_ipc` | `rattle_expanded` | 9.004 | 5.183 | no |
| [indices-1m.json](indices-1m.json) | 1,000,000 | `packed_expr` | `rattle_expanded` | 4.144 | 3.167 | no |
| [indices-1m.json](indices-1m.json) | 1,000,000 | `packed_convert` | `rattle` | 4.588 | 3.318 | no |
| [indices-1m.json](indices-1m.json) | 1,000,000 | `joins_dense` | `rattle` | 10.752 | 3.136 | no |
| [indices-before-1m.json](indices-before-1m.json) | 1,000,000 | `packed_ipc` | `rattle` | 7.345 | 5.222 | no |
| [indices-before-1m.json](indices-before-1m.json) | 1,000,000 | `packed_ipc` | `rattle_expanded` | 8.793 | 5.222 | no |
| [indices-before-1m.json](indices-before-1m.json) | 1,000,000 | `packed_parquet` | `rattle` | 11.916 | 11.253 | yes |
| [indices-before-1m.json](indices-before-1m.json) | 1,000,000 | `packed_expr` | `rattle_expanded` | 5.111 | 3.207 | no |
| [indices-before-1m.json](indices-before-1m.json) | 1,000,000 | `packed_convert` | `rattle` | 5.875 | 3.475 | no |
| [indices-before-1m.json](indices-before-1m.json) | 1,000,000 | `joins_dense` | `rattle` | 10.321 | 3.216 | no |
| [indices-before-1m.json](indices-before-1m.json) | 1,000,000 | `matchtime_interleaved_backward` | `rattle` | 25.492 | 21.097 | no |
| [indices-tuning-1m.json](indices-tuning-1m.json) | 1,000,000 | `packed_convert` | `rattle` | 5.061 | 3.760 | no |
| [indices-tuning-1m.json](indices-tuning-1m.json) | 1,000,000 | `packed_expr` | `rattle` | 4.200 | 3.326 | no |
| [indices-tuning-1m.json](indices-tuning-1m.json) | 1,000,000 | `packed_expr` | `rattle_expanded` | 4.259 | 3.326 | no |
| [indices-tuning-1m.json](indices-tuning-1m.json) | 1,000,000 | `packed_ipc` | `rattle_expanded` | 7.978 | 5.425 | no |
| [local.json](local.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.443 | 2.903 | yes |
| [local.json](local.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.193 | 2.903 | yes |
| [many.json](many.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.297 | 2.720 | no |
| [many.json](many.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.182 | 2.720 | no |
| [many.json](many.json) | 1,000,000 | `group_sum` | `rattle_generic` | 30.261 | 17.051 | no |
| [million.json](million.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.375 | 2.956 | no |
| [million.json](million.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.193 | 2.956 | yes |
| [million.json](million.json) | 1,000,000 | `group_sum` | `rattle_generic` | 88.853 | 50.060 | no |
| [paths-3081b4b-groups.json](paths-3081b4b-groups.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.640 | 3.031 | yes |
| [paths-3081b4b-groups.json](paths-3081b4b-groups.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.433 | 3.031 | yes |
| [paths-3081b4b-groups.json](paths-3081b4b-groups.json) | 1,000,000 | `group_sum` | `rattle_generic` | 83.756 | 48.742 | no |
| [paths-3081b4b-rows.json](paths-3081b4b-rows.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.634 | 2.861 | no |
| [paths-3081b4b-rows.json](paths-3081b4b-rows.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.353 | 2.861 | no |
| [paths-3081b4b-scan.json](paths-3081b4b-scan.json) | 1,000,000 | `ipc` | `rattle_full` | 8.640 | 5.315 | no |
| [paths-3081b4b-scan.json](paths-3081b4b-scan.json) | 1,000,000 | `ipc` | `rattle_collect` | 8.415 | 5.315 | no |
| [paths-3081b4b-series.json](paths-3081b4b-series.json) | 1,000,000 | `joins_dense` | `rattle` | 10.187 | 3.167 | no |
| [paths-3081b4b-series.json](paths-3081b4b-series.json) | 1,000,000 | `packed_ipc` | `rattle_expanded` | 8.787 | 5.143 | no |
| [paths-3081b4b-series.json](paths-3081b4b-series.json) | 1,000,000 | `packed_expr` | `rattle_expanded` | 3.905 | 3.003 | no |
| [paths-3081b4b-series.json](paths-3081b4b-series.json) | 1,000,000 | `packed_convert` | `rattle` | 4.553 | 3.370 | no |
| [paths-41cd03d-groups.json](paths-41cd03d-groups.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.618 | 2.947 | no |
| [paths-41cd03d-groups.json](paths-41cd03d-groups.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.347 | 2.947 | yes |
| [paths-41cd03d-groups.json](paths-41cd03d-groups.json) | 1,000,000 | `group_sum` | `rattle_generic` | 82.988 | 48.344 | no |
| [paths-41cd03d-rows.json](paths-41cd03d-rows.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.583 | 2.872 | no |
| [paths-41cd03d-rows.json](paths-41cd03d-rows.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.354 | 2.872 | yes |
| [paths-41cd03d-scan.json](paths-41cd03d-scan.json) | 1,000,000 | `ipc` | `rattle_full` | 9.074 | 5.473 | no |
| [paths-41cd03d-scan.json](paths-41cd03d-scan.json) | 1,000,000 | `ipc` | `rattle_collect` | 8.405 | 5.473 | no |
| [paths-41cd03d-scan.json](paths-41cd03d-scan.json) | 1,000,000 | `parquet` | `rattle_collect` | 9.532 | 9.426 | yes |
| [paths-41cd03d-series.json](paths-41cd03d-series.json) | 1,000,000 | `joins_dense` | `rattle` | 10.400 | 3.067 | no |
| [paths-41cd03d-series.json](paths-41cd03d-series.json) | 1,000,000 | `packed_ipc` | `rattle` | 5.134 | 5.086 | yes |
| [paths-41cd03d-series.json](paths-41cd03d-series.json) | 1,000,000 | `packed_ipc` | `rattle_expanded` | 9.023 | 5.086 | no |
| [paths-41cd03d-series.json](paths-41cd03d-series.json) | 1,000,000 | `packed_expr` | `rattle_expanded` | 3.297 | 2.990 | yes |
| [paths-41cd03d-series.json](paths-41cd03d-series.json) | 1,000,000 | `packed_convert` | `rattle` | 3.860 | 3.249 | no |
| [previous.json](previous.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.499 | 2.822 | no |
| [previous.json](previous.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.246 | 2.822 | no |
| [previous.json](previous.json) | 1,000,000 | `group_sum` | `rattle` | 29.215 | 16.650 | no |
| [previous.json](previous.json) | 1,000,000 | `group_sum` | `rattle_generic` | 27.777 | 16.650 | no |
| [queries-100k.json](queries-100k.json) | 100,000 | `file` | `rattle_full` | 3.466 | 2.418 | no |
| [queries-100k.json](queries-100k.json) | 100,000 | `text` | `rattle_utf8` | 4.035 | 2.908 | no |
| [queries-1m.json](queries-1m.json) | 1,000,000 | `file` | `rattle_full` | 49.923 | 5.421 | no |
| [queries-1m.json](queries-1m.json) | 1,000,000 | `group` | `rattle_concat` | 49.455 | 32.994 | no |
| [queries-1m.json](queries-1m.json) | 1,000,000 | `group` | `rattle_report` | 41.303 | 32.994 | no |
| [queries-1m.json](queries-1m.json) | 1,000,000 | `text` | `rattle_utf8` | 41.030 | 24.543 | no |
| [queries-before-text-1m.json](queries-before-text-1m.json) | 1,000,000 | `file` | `rattle_full` | 48.986 | 5.419 | no |
| [queries-before-text-1m.json](queries-before-text-1m.json) | 1,000,000 | `text` | `rattle_utf8` | 26.832 | 23.589 | no |
| [queries-recheck-1m.json](queries-recheck-1m.json) | 1,000,000 | `file` | `rattle_full` | 61.325 | 5.632 | no |
| [queries-recheck-1m.json](queries-recheck-1m.json) | 1,000,000 | `group` | `rattle_concat` | 44.287 | 32.105 | no |
| [queries-recheck-1m.json](queries-recheck-1m.json) | 1,000,000 | `group` | `rattle_report` | 38.313 | 32.105 | no |
| [queries-series-1m.json](queries-series-1m.json) | 1,000,000 | `file` | `rattle_full` | 44.476 | 5.186 | no |
| [quoted.json](quoted.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.320 | 2.910 | no |
| [quoted.json](quoted.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.157 | 2.910 | no |
| [results.json](results.json) | 100,000 | `group_sum` | `rattle` | 1.779 | 1.287 | no |
| [results.json](results.json) | 100,000 | `csv_group_sum` | `rattle` | 8.272 | 7.443 | no |
| [results.json](results.json) | 1,000,000 | `group_sum` | `rattle` | 17.856 | 9.686 | no |
| [results.json](results.json) | 1,000,000 | `csv_group_sum` | `rattle` | 91.475 | 48.012 | no |
| [scan-1m.json](scan-1m.json) | 1,000,000 | `report` | `rattle_named` | 43.741 | 30.086 | no |
| [scan-1m.json](scan-1m.json) | 1,000,000 | `ipc` | `rattle_full` | 8.929 | 4.949 | no |
| [scan-1m.json](scan-1m.json) | 1,000,000 | `parquet` | `rattle_full` | 11.975 | 9.357 | no |
| [scan-before-1m.json](scan-before-1m.json) | 1,000,000 | `report` | `rattle_named` | 43.785 | 28.443 | no |
| [scan-before-1m.json](scan-before-1m.json) | 1,000,000 | `csv` | `rattle_scan` | 52.031 | 37.223 | no |
| [scan-before-1m.json](scan-before-1m.json) | 1,000,000 | `ipc` | `rattle_full` | 10.896 | 5.106 | no |
| [scan-before-1m.json](scan-before-1m.json) | 1,000,000 | `parquet` | `rattle_full` | 14.111 | 8.634 | no |
| [scan-recheck-1m.json](scan-recheck-1m.json) | 1,000,000 | `ipc` | `rattle_full` | 9.774 | 5.459 | no |
| [scan-recheck-1m.json](scan-recheck-1m.json) | 1,000,000 | `ipc` | `rattle_collect` | 9.646 | 5.459 | no |
| [series-1m.json](series-1m.json) | 1,000,000 | `joins_dense` | `rattle` | 10.012 | 2.858 | no |
| [series-1m.json](series-1m.json) | 1,000,000 | `aligned_few` | `rattle` | 9.013 | 8.991 | yes |
| [series-borrowed-1m.json](series-borrowed-1m.json) | 1,000,000 | `joins_dense` | `rattle` | 14.735 | 3.216 | no |
| [series-initial-200k.json](series-initial-200k.json) | 200,000 | `joins_nullable` | `rattle` | 21.951 | 13.205 | no |
| [sparse.json](sparse.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.346 | 2.866 | yes |
| [sparse.json](sparse.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.162 | 2.866 | yes |
| [sparse.json](sparse.json) | 1,000,000 | `group_sum` | `rattle_generic` | 30.933 | 26.042 | yes |
| [transforms.json](transforms.json) | 1,000,000 | `filter_project` | `rattle_eager` | 3.504 | 3.038 | no |
| [transforms.json](transforms.json) | 1,000,000 | `filter_project` | `rattle_lazy` | 3.330 | 3.038 | yes |
| [workflows-100k.json](workflows-100k.json) | 100,000 | `top` | `rattle_old` | 2.147 | 1.071 | yes |
| [workflows-100k.json](workflows-100k.json) | 100,000 | `project` | `rattle_old` | 1.691 | 1.423 | yes |
| [workflows-100k.json](workflows-100k.json) | 100,000 | `file_top` | `rattle_old` | 4.045 | 2.648 | no |
| [workflows-1m.json](workflows-1m.json) | 1,000,000 | `top` | `rattle_old` | 27.586 | 6.859 | no |
| [workflows-1m.json](workflows-1m.json) | 1,000,000 | `project` | `rattle_old` | 33.733 | 3.188 | no |
| [workflows-1m.json](workflows-1m.json) | 1,000,000 | `project` | `rattle_new` | 4.205 | 3.188 | yes |
| [workflows-1m.json](workflows-1m.json) | 1,000,000 | `file_top` | `rattle_old` | 63.159 | 9.933 | no |
| [workflows-recheck-1m.json](workflows-recheck-1m.json) | 1,000,000 | `top` | `rattle_old` | 28.687 | 6.358 | no |
| [workflows-recheck-1m.json](workflows-recheck-1m.json) | 1,000,000 | `project` | `rattle_old` | 25.150 | 3.299 | no |
| [workflows-recheck-1m.json](workflows-recheck-1m.json) | 1,000,000 | `file_top` | `rattle_old` | 54.793 | 9.720 | no |
