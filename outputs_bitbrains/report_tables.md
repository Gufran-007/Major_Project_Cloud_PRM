# Phase-III report tables, filled from C:\Users\Gufran\Documents\MyProject\cloud-prm\outputs_bitbrains

Result folders found:
  - .  (residual window: 48)  [by_segment, per_machine, policy_comparison, policy_per_machine, summary]
  - out_abl  (residual window: 48)  [ablation, by_segment, per_machine, summary]
  - out_w12  (residual window: 12)  [by_segment, per_machine, policy_comparison, policy_per_machine, summary]
  - out_w192  (residual window: 192)  [by_segment, per_machine, policy_comparison, policy_per_machine, summary]
  - out_w24  (residual window: 24)  [by_segment, per_machine, policy_comparison, policy_per_machine, summary]
  - out_w48  (residual window: 48)  [by_segment, per_machine, policy_comparison, policy_per_machine, summary]
  - out_w96  (residual window: 96)  [by_segment, per_machine, policy_comparison, policy_per_machine, summary]

Using **.** as the default run for Tables 4, 5, 6, 8, 9.

### Table 4 - Policy calibration
_mean over 11 machines and 4 provisioning delays_

| Policy | Parameter calibrated | Value selected (validation) | Violation rate achieved (test) % | Target % |
|---|---|---|---|---|
| Predictive | Margin multiplier k | 5 (range 2–10) | 6.10 | 5.0 |
| Reactive | Scale-up threshold | 0.95 (range 0.5–0.95) | 4.35 | 5.0 |

### Table 4a - calibration by provisioning delay (supporting detail)

| Delay | Policy | Value selected | Violation achieved (test) % | Target % |
|---|---|---|---|---|
| 0 | Predictive | 2.5 (range 2–6) | 4.01 | 5.0 |
| 0 | Reactive | 0.95 (range 0.5–0.95) | 3.70 | 5.0 |
| 1 | Predictive | 3.5 (range 2.5–10) | 5.79 | 5.0 |
| 1 | Reactive | 0.95 (range 0.5–0.95) | 4.19 | 5.0 |
| 3 | Predictive | 5 (range 3–10) | 7.41 | 5.0 |
| 3 | Reactive | 0.5 (range 0.5–0.95) | 4.35 | 5.0 |
| 6 | Predictive | 8 (range 2.5–10) | 7.18 | 5.0 |
| 6 | Reactive | 0.5 (range 0.5–0.95) | 5.15 | 5.0 |

### Table 5 - Predictive against reactive allocation

| Delay | Policy | SLA violation % | Utilisation % | Idle capacity | Energy proxy (Wh) | Cost J |
|---|---|---|---|---|---|---|
| 0 | Predictive | 4.01 | 76.94 | 2.43 | 3296.8 | 2.63 |
| 0 | Reactive | 3.70 | 58.07 | 5.93 | 3569.5 | 6.11 |
| 1 | Predictive | 5.79 | 69.32 | 4.20 | 3491.8 | 4.49 |
| 1 | Reactive | 4.19 | 58.01 | 6.03 | 3584.7 | 6.24 |
| 3 | Predictive | 7.41 | 66.53 | 4.97 | 3623.8 | 5.34 |
| 3 | Reactive | 4.35 | 57.28 | 6.26 | 3610.4 | 6.47 |
| 6 | Predictive | 7.18 | 64.80 | 5.75 | 3778.0 | 6.11 |
| 6 | Reactive | 5.15 | 56.31 | 6.25 | 3613.3 | 6.51 |

### Table 6 - Effect of provisioning delay on the predictive advantage

| Provisioning delay | Utilisation gain (pp) | Idle capacity reduction | Energy proxy change % | Cost J reduction |
|---|---|---|---|---|
| 0 intervals | +18.88 | 41.0% of reactive | -7.64 | 57.0% lower |
| 1 interval (5 min) | +11.31 | 69.6% of reactive | -2.59 | 28.1% lower |
| 3 intervals (15 min) | +9.24 | 79.4% of reactive | +0.37 | 17.6% lower |
| 6 intervals (30 min) | +8.49 | 92.1% of reactive | +4.56 | 6.0% lower |

### Table 7 - Residual-window sensitivity
_predictive policy, averaged over machines and delays; source: calibrated predictive policy_

| Residual window | Mean margin | SLA violation % | Utilisation % | Cost J |
|---|---|---|---|---|
| 12 intervals (1 h) | 4.14 | 5.97 | 68.30 | 4.70 |
| 24 intervals (2 h) | 4.28 | 5.84 | 68.62 | 4.84 |
| 48 intervals (4 h) | 4.08 | 6.10 | 69.40 | 4.64 |
| 96 intervals (8 h) | 4.46 | 6.28 | 68.86 | 5.07 |
| 192 intervals (16 h) | 5.31 | 6.30 | 67.29 | 5.95 |

- lowest violation rate: window 24 (5.84%)
- lowest cost J: window 48 (4.64)
- the two criteria disagree, so the choice of window depends on the cost weights - see Table 7a

### Table 7a - which residual window wins as an SLA breach gets dearer
_alpha = 1; the project's configured beta is 5_

| beta (price of one breach, in units of idle capacity) | Window with the lowest J | J at that window | Its violation % | Its idle capacity |
|---|---|---|---|---|
| 0 | 48 intervals (4 h) | 4.34 | 6.10 | 4.34 |
| 1 | 48 intervals (4 h) | 4.40 | 6.10 | 4.34 |
| 2 | 48 intervals (4 h) | 4.46 | 6.10 | 4.34 |
| 5 | 48 intervals (4 h) | 4.64 | 6.10 | 4.34 |
| 10 | 48 intervals (4 h) | 4.95 | 6.10 | 4.34 |
| 20 | 48 intervals (4 h) | 5.56 | 6.10 | 4.34 |
| 50 | 12 intervals (1 h) | 7.38 | 5.97 | 4.40 |
| 100 | 12 intervals (1 h) | 10.37 | 5.97 | 4.40 |

- window 24 overtakes window 48 on cost once beta exceeds 83.1, i.e. once one SLA breach is priced above about 83 units of idle capacity

### Table 8 - One fixed policy, different forecasters driving it
_allocation policy and margin rule held constant; only the forecaster is swapped_

| Forecaster driving the fixed policy | Forecast MAE | Skill vs naive % | SLA violation % | Utilisation % |
|---|---|---|---|---|
| Naive persistence | 1.2736 | 0.00 | 12.07 | 83.73 |
| Seasonal naive | 2.2229 | -74.54 | 15.99 | 73.69 |
| ARIMA | 1.5198 | -19.33 | 14.90 | 81.64 |
| Ridge regression | 0.9907 | 22.21 | 12.75 | 85.56 |
| Gradient boosting | 0.9808 | 22.99 | 11.12 | 86.63 |

### Table 9 - Computational cost
_a 5-minute interval is 300,000 ms; the verdict column scales one-row inference to a 10,000-machine estate_

| Component | Training time (s) | Inference (ms per row) | Within a 5-minute interval? |
|---|---|---|---|
| Naive persistence | 0.000 | 0.0003 | Yes - 0.0% of the budget at 10,000 machines |
| Seasonal naive | 0.000 | 0.0004 | Yes - 0.0% of the budget at 10,000 machines |
| ARIMA | 1.386 | 22.6400 | Yes - 75.5% of the budget at 10,000 machines |
| Ridge regression | 0.023 | 0.0031 | Yes - 0.0% of the budget at 10,000 machines |
| Gradient boosting | 1.438 | 0.0139 | Yes - 0.0% of the budget at 10,000 machines |

---
Any cell reading [no data] has nothing behind it in the CSVs. Leave it empty in the report or say in the text why it is absent - do not fill it by hand.
