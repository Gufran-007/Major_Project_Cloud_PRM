from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from .residuals import ResidualTracker


@dataclass
class PolicyDecision:

    capacity: float
    margin: float
    reason: str = ""


class BasePolicy:

    name = "base"

    def decide(self, t: int, observed_now: float,
               forecast: Optional[float]) -> PolicyDecision:
        raise NotImplementedError

    def observe(self, y_true: float, y_pred: Optional[float]) -> None:
        """Called after the truth is known. Default: ignore it."""
        return None

class ReactiveThresholdPolicy(BasePolicy):

    name = "reactive"

    def __init__(self, scale_up_at: float = 0.80, scale_down_at: float = 0.50,
                 step: float = 0.20, initial: float = 50.0,
                 min_capacity: float = 1.0, smoothing: int = 3):
        self.up, self.down, self.step = scale_up_at, scale_down_at, step
        self.capacity = float(initial)
        self.min_capacity = min_capacity
        self.smoothing = smoothing
        self._recent: list[float] = []

    def decide(self, t: int, observed_now: float, forecast=None) -> PolicyDecision:
        self._recent.append(observed_now)
        if len(self._recent) > self.smoothing:
            self._recent.pop(0)

        level = float(np.mean(self._recent))
        util = level / max(self.capacity, 1e-9)

        reason = "hold"
        if util > self.up:
            self.capacity *= (1.0 + self.step)
            reason = "scale up"
        elif util < self.down:
            self.capacity = max(self.min_capacity, self.capacity * (1.0 - self.step))
            reason = "scale down"

        return PolicyDecision(capacity=self.capacity, margin=0.0, reason=reason)


class PredictiveMarginPolicy(BasePolicy):

    name = "predictive"

    def __init__(self, residual_window: int = 48, k: float = 1.5,
                 min_capacity: float = 1.0, floor_on_observed: bool = True):
        self.tracker = ResidualTracker(window=residual_window, k=k)
        self.min_capacity = min_capacity

        self.floor_on_observed = floor_on_observed

    def decide(self, t: int, observed_now: float,
               forecast: Optional[float]) -> PolicyDecision:
        if forecast is None:                     
            return PolicyDecision(capacity=max(self.min_capacity, observed_now),
                                  margin=0.0, reason="warmup")
        margin = self.tracker.margin()
        cap = forecast + margin
        if self.floor_on_observed:
            cap = max(cap, observed_now)
        return PolicyDecision(capacity=max(self.min_capacity, cap),
                              margin=margin, reason="forecast+margin")

    def observe(self, y_true: float, y_pred: Optional[float]) -> None:
        if y_pred is not None:
            self.tracker.update(y_true, y_pred)

def asymmetric_cost(demand: np.ndarray, allocated: np.ndarray,
                    alpha: float = 1.0, beta: float = 5.0,
                    gamma: float = 0.0) -> dict:

    d, a = np.asarray(demand, float), np.asarray(allocated, float)
    idle = np.clip(a - d, 0, None)
    unmet = np.clip(d - a, 0, None)
    viol = (a < d)
    return {
        "alpha": alpha, "beta": beta, "gamma": gamma,
        "mean_idle": float(np.mean(idle)),
        "violation_rate": float(np.mean(viol)),
        "mean_unmet": float(np.mean(unmet)),
        "cost_J": float(alpha * np.mean(idle) + beta * np.mean(viol)
                        + gamma * np.mean(unmet)),
    }
