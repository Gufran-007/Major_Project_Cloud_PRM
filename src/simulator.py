from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from .policy import BasePolicy, asymmetric_cost


@dataclass
class SimResult:
    policy: str
    demand: np.ndarray
    allocated: np.ndarray
    margin: np.ndarray
    metrics: Dict[str, float] = field(default_factory=dict)


def replay(demand: np.ndarray,
           policy: BasePolicy,
           forecasts: Optional[np.ndarray] = None,
           provisioning_delay: int = 3,
           idle_power_w: float = 120.0,
           peak_power_w: float = 300.0) -> SimResult:

    n = len(demand)
    demand = np.asarray(demand, dtype=float)
    delay = int(provisioning_delay)

    pipeline: deque[float] = deque([float(demand[0])] * delay, maxlen=delay) \
        if delay > 0 else deque()

    allocated = np.zeros(n)
    margins = np.zeros(n)

    for t in range(n):
        fc = None
        if forecasts is not None and t < len(forecasts):
            fc = float(forecasts[t])

        if delay == 0:

            last_finished = float(demand[t - 1]) if t > 0 else float(demand[0])
            d = policy.decide(t, observed_now=last_finished, forecast=fc)
            margins[t] = d.margin
            allocated[t] = d.capacity
        else:
            allocated[t] = pipeline[0]
            last_finished = float(demand[t - 1]) if t > 0 else float(demand[0])
            d = policy.decide(t, observed_now=last_finished, forecast=fc)
            margins[t] = d.margin
            pipeline.append(d.capacity)

        policy.observe(float(demand[t]), fc)

    served = np.minimum(demand, allocated)
    idle = np.clip(allocated - demand, 0, None)
    unmet = np.clip(demand - allocated, 0, None)
    total_alloc = float(np.sum(np.clip(allocated, 0, None)))

    util_frac = np.clip(served / np.where(allocated <= 0, np.nan, allocated), 0, 1)
    machines_on = np.clip(allocated, 0, None) / 100.0
    power = machines_on * (idle_power_w +
                           (peak_power_w - idle_power_w) * np.nan_to_num(util_frac))
    energy_wh = float(np.nansum(power) * (5.0 / 60.0))    # 5-minute intervals

    cost = asymmetric_cost(demand, allocated)

    metrics = {
        "sla_violation_pct": float(np.mean(allocated < demand) * 100),
        "mean_utilisation_pct": (float(np.sum(served)) / total_alloc * 100)
                                if total_alloc > 0 else float("nan"),
        "mean_idle_capacity": float(np.mean(idle)),
        "unmet_demand_total": float(np.sum(unmet)),
        "mean_allocated": float(np.mean(allocated)),
        "mean_margin": float(np.mean(margins)),
        "energy_proxy_wh": energy_wh,
        "cost_J": cost["cost_J"],
        "provisioning_delay": provisioning_delay,
    }
    return SimResult(policy=policy.name, demand=demand,
                     allocated=allocated, margin=margins, metrics=metrics)


def compare_policies(demand: np.ndarray, forecasts: np.ndarray,
                     delays: List[int] = (0, 1, 3, 6),
                     residual_window: int = 48, k: float = 1.5) -> List[dict]:

    from .policy import ReactiveThresholdPolicy, PredictiveMarginPolicy

    rows = []
    for delay in delays:
        for make in (
            lambda: ReactiveThresholdPolicy(initial=float(np.mean(demand[:20]))),
            lambda: PredictiveMarginPolicy(residual_window=residual_window, k=k),
        ):
            pol = make()
            fc = forecasts if pol.name == "predictive" else None
            res = replay(demand, pol, forecasts=fc, provisioning_delay=delay)
            rows.append({"provisioning_delay": delay, "policy": pol.name,
                         **{kk: round(vv, 4) for kk, vv in res.metrics.items()}})
    return rows

def _violation_rate(demand, policy_factory, forecasts, delay) -> float:
    return replay(demand, policy_factory(), forecasts=forecasts,
                  provisioning_delay=delay).metrics["sla_violation_pct"]


def calibrate(demand: np.ndarray, forecasts: Optional[np.ndarray],
              policy_factory, param_grid: List[float],
              target_violation_pct: float, delay: int) -> float:

    best, best_gap = param_grid[0], float("inf")
    for p in param_grid:
        v = _violation_rate(demand, lambda: policy_factory(p), forecasts, delay)
        gap = abs(v - target_violation_pct)
        if gap < best_gap:
            best, best_gap = p, gap
    return best


def compare_calibrated(demand_val: np.ndarray, fc_val: Optional[np.ndarray],
                       demand_test: np.ndarray, fc_test: Optional[np.ndarray],
                       delays=(0, 1, 3, 6),
                       target_violation_pct: float = 5.0,
                       residual_window: int = 48) -> List[dict]:

    from .policy import ReactiveThresholdPolicy, PredictiveMarginPolicy

    rows = []
    for delay in delays:

        k_grid = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0,
                  3.5, 4.0, 5.0, 6.0, 8.0, 10.0]
        k = calibrate(demand_val, fc_val,
                      lambda p: PredictiveMarginPolicy(residual_window=residual_window, k=p),
                      k_grid, target_violation_pct, delay)
        res_p = replay(demand_test, PredictiveMarginPolicy(residual_window=residual_window, k=k),
                       forecasts=fc_test, provisioning_delay=delay)
        if k == max(k_grid):
            print(f"    [calibrate] WARNING delay {delay}: k selected at the top "
                  f"of the grid ({k}). The grid is binding - widen it before "
                  f"trusting this row.")
        rows.append({"provisioning_delay": delay, "policy": "predictive",
                     "calibrated_param": f"k={k}",
                     **{kk: round(vv, 4) for kk, vv in res_p.metrics.items()}})


        up_grid = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
        init = float(np.mean(demand_val[:20])) if len(demand_val) >= 20 else float(np.mean(demand_val))
        up = calibrate(demand_val, None,
                       lambda p: ReactiveThresholdPolicy(scale_up_at=p, initial=init),
                       up_grid, target_violation_pct, delay)
        init_t = float(np.mean(demand_test[:20]))
        res_r = replay(demand_test, ReactiveThresholdPolicy(scale_up_at=up, initial=init_t),
                       forecasts=None, provisioning_delay=delay)
        if up == max(up_grid):
            print(f"    [calibrate] WARNING delay {delay}: scale_up_at selected at "
                  f"the top of the grid ({up}). The grid is binding.")
        rows.append({"provisioning_delay": delay, "policy": "reactive",
                     "calibrated_param": f"scale_up_at={up}",
                     **{kk: round(vv, 4) for kk, vv in res_r.metrics.items()}})
    return rows
