# Mid-term report tables, filled from C:\Users\Gufran\Documents\MyProject\cloud-prm\outputs_bitbrains

- results_summary.csv: found
- results_by_segment.csv: found
- results_per_machine.csv: found
- results_ablation.csv: found

### Mid-term Table 1 - Forecast accuracy, pooled across machines
_means across machines; source: results_summary.csv_

| Model | MAE | RMSE | sMAPE % | R2 | Under-pred. rate % | Skill vs naive % |
|---|---|---|---|---|---|---|
| Naive persistence | 1.2736 | 2.5751 | 17.05 | 0.480 | 45.6 | 0.0 (reference) |
| Seasonal naive | 2.2229 | 3.9625 | 25.11 | -0.147 | 48.6 | -74.54 |
| ARIMA | 1.5198 | 2.7392 | 23.87 | 0.397 | 42.9 | -19.33 |
| Ridge regression | 0.9907 | 1.8369 | 20.77 | 0.691 | 43.9 | 22.21 |
| Gradient boosting | 0.9808 | 1.8577 | 17.19 | 0.668 | 37.8 | 22.99 |
| LSTM | [not run] | [not run] | [not run] | [not run] | [not run] | [not run] |
| GRU | [not run] | [not run] | [not run] | [not run] | [not run] | [not run] |

### Mid-term Table 2 - Accuracy by predictability segment
_machines split at the median naive MAE; skill computed within each segment; source: results_by_segment.csv_

| Model | MAE (predictable) | MAE (volatile) | Skill % (predictable) | Skill % (volatile) | n machines (predictable / volatile) |
|---|---|---|---|---|---|
| Naive persistence | 0.2419 | 2.3052 | 0.0 | 0.0 | 6 / 6 |
| ARIMA | 0.6912 | 2.3484 | -185.74 | -1.87 | 6 / 6 |
| Ridge regression | 0.4273 | 1.5542 | -76.64 | +32.58 | 6 / 6 |
| Gradient boosting | 0.4319 | 1.5296 | -78.54 | +33.65 | 6 / 6 |
| LSTM | [not run] | [not run] | [not run] | [not run] | [not run] |

### Mid-term Table 3 - One fixed policy, each model driving it
_margin rule and policy held constant at k = 1.5; source: results_summary.csv_

| Model driving the policy | SLA violation % | Effective utilisation % | Unmet demand (total) | Mean margin |
|---|---|---|---|---|
| Naive persistence | 12.07 | 83.73 | 657.0 | 0.997 |
| ARIMA | 14.90 | 81.64 | 423.3 | 1.900 |
| Ridge regression | 12.75 | 85.56 | 272.0 | 1.347 |
| Gradient boosting | 11.12 | 86.63 | 285.7 | 1.139 |
| LSTM | [not run] | [not run] | [not run] | [not run] |

### Mid-term Table 4 - Training and inference cost
_a 5-minute interval is 300,000 ms_

| Model | Training time (s) | Inference (ms per row) | Deployable within a 5-min interval? |
|---|---|---|---|
| Naive persistence | 0.000 | 0.0003 | Yes - 0.00% of the interval at 10,000 machines |
| ARIMA | 1.386 | 22.6400 | Yes - 75.47% of the interval at 10,000 machines |
| Ridge regression | 0.023 | 0.0031 | Yes - 0.01% of the interval at 10,000 machines |
| Gradient boosting | 1.438 | 0.0139 | Yes - 0.05% of the interval at 10,000 machines |
| LSTM | [not run] | [not run] | [not run] |

### Mid-term Table 5 - Feature-group ablation
_one model (gradient boosting) throughout, so the comparison is of feature sets and not of models; source: results_ablation.csv_

| Feature group removed | MAE | Change vs full set | Interpretation |
|---|---|---|---|
| None (full feature set) | 0.9808 | reference | - |
| Lagged utilisation | 1.3075 | +33.31% | the group earns its place |
| Rolling statistics | 1.0053 | +2.50% | the group earns its place |
| Calendar variables | 0.9560 | -2.53% | removing it HELPS - the group was adding noise |
| Cross-resource ratios | 0.9846 | +0.39% | no measurable contribution |

---
Cells reading [not run] have no data behind them. Leave them empty in the report and say in the text why, or delete the row. Do not fill them by hand.
