from __future__ import annotations

import time
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge


class BaseForecaster:
    name = "base"
    needs_scaling = False           # tree models do not care; linear models do

    def __init__(self, **kw):
        self.params = kw
        self.fit_seconds: float = 0.0
        self.predict_ms_per_row: float = 0.0

    def fit(self, X_tr, y_tr, X_va=None, y_va=None):
        t0 = time.perf_counter()
        self._fit(X_tr, y_tr, X_va, y_va)
        self.fit_seconds = time.perf_counter() - t0
        return self

    def predict(self, X) -> np.ndarray:
        t0 = time.perf_counter()
        out = self._predict(X)
        elapsed = time.perf_counter() - t0
        self.predict_ms_per_row = (elapsed / max(1, len(X))) * 1000
        return np.asarray(out, dtype=float).ravel()

    def _fit(self, X_tr, y_tr, X_va, y_va): raise NotImplementedError
    def _predict(self, X): raise NotImplementedError

class NaivePersistence(BaseForecaster):

    name = "naive"

    def _fit(self, X_tr, y_tr, X_va, y_va):
        self.col_ = self._lag1_column(X_tr)
        return self

    @staticmethod
    def _lag1_column(X) -> str:

        for suffix in ("_lag0", "_lag1"):
            for c in X.columns:
                if c.endswith(suffix) and c.startswith("cpu"):
                    return c
        cands = [c for c in X.columns if "_lag" in c]
        return min(cands, key=lambda c: int(c.rsplit("lag", 1)[1]))

    def _predict(self, X):
        return X[self.col_].to_numpy()


class SeasonalNaive(BaseForecaster):

    name = "seasonal_naive"

    def _fit(self, X_tr, y_tr, X_va, y_va):
        cands = [c for c in X_tr.columns if c.startswith("cpu") and "_lag" in c]
        self.col_ = max(cands, key=lambda c: int(c.rsplit("lag", 1)[1]))
        return self

    def _predict(self, X):
        return X[self.col_].to_numpy()


class RidgeForecaster(BaseForecaster):
 
    name = "ridge"
    needs_scaling = True

    def _fit(self, X_tr, y_tr, X_va, y_va):
        best, best_mae = None, np.inf

        for alpha in (0.1, 1.0, 10.0, 100.0):
            m = Ridge(alpha=alpha).fit(X_tr, y_tr)
            if X_va is None or len(X_va) == 0:
                best = m; break
            mae = float(np.mean(np.abs(m.predict(X_va) - y_va)))
            if mae < best_mae:
                best, best_mae = m, mae
        self.model_ = best
        return self

    def _predict(self, X):
        return self.model_.predict(X)

class HistGBForecaster(BaseForecaster):

    name = "hgb"

    def _fit(self, X_tr, y_tr, X_va, y_va):
        best, best_mae = None, np.inf
        for lr, leaves in ((0.05, 31), (0.1, 31), (0.1, 63)):
            m = HistGradientBoostingRegressor(
                learning_rate=lr, max_leaf_nodes=leaves,
                max_iter=300, early_stopping=True, random_state=0,
            ).fit(X_tr, y_tr)
            if X_va is None or len(X_va) == 0:
                best = m; break
            mae = float(np.mean(np.abs(m.predict(X_va) - y_va)))
            if mae < best_mae:
                best, best_mae = m, mae
        self.model_ = best
        return self

    def _predict(self, X):
        return self.model_.predict(X)


class RandomForestForecaster(BaseForecaster):
    name = "rf"

    def _fit(self, X_tr, y_tr, X_va, y_va):
        self.model_ = RandomForestRegressor(
            n_estimators=200, min_samples_leaf=3, n_jobs=-1, random_state=0
        ).fit(X_tr, y_tr)
        return self

    def _predict(self, X):
        return self.model_.predict(X)

class ArimaForecaster(BaseForecaster):

    name = "arima"

    def _fit(self, X_tr, y_tr, X_va, y_va):
        from statsmodels.tsa.arima.model import ARIMA
        self.ARIMA = ARIMA
        self.history_ = np.asarray(y_tr, dtype=float)
        self.order_ = (2, 0, 1)
        self.res_ = ARIMA(self.history_, order=self.order_).fit()
        return self

    def _predict(self, X):

        obs = self._observed_history(X)
        res = self.res_
        preds = []
        for i in range(len(X)):
            preds.append(float(np.asarray(res.forecast(steps=1))[0]))
            if i < len(obs):
                res = res.append([obs[i]], refit=False)
        return np.asarray(preds, dtype=float)

    @staticmethod
    def _observed_history(X) -> np.ndarray:

        for suffix in ("_lag0", "_lag1"):
            for c in X.columns:
                if c.endswith(suffix) and c.startswith("cpu"):
                    return X[c].to_numpy(dtype=float)
        return X.iloc[:, 0].to_numpy(dtype=float)


class LSTMForecaster(BaseForecaster):

    name = "lstm"
    needs_scaling = True

    def _fit(self, X_tr, y_tr, X_va, y_va):
        import torch                                        
        import torch.nn as nn

        torch.manual_seed(0)
        self.torch = torch
        Xt = torch.tensor(X_tr.to_numpy(), dtype=torch.float32).unsqueeze(1)
        yt = torch.tensor(np.asarray(y_tr), dtype=torch.float32).view(-1, 1)

        class Net(nn.Module):
            def __init__(self, n_in):
                super().__init__()
                self.rnn = nn.LSTM(n_in, 64, batch_first=True)
                self.head = nn.Linear(64, 1)

            def forward(self, x):
                out, _ = self.rnn(x)
                return self.head(out[:, -1, :])

        self.model_ = Net(Xt.shape[-1])
        opt = torch.optim.Adam(self.model_.parameters(), lr=1e-3)
        lossf = nn.L1Loss()                     
        ds = torch.utils.data.TensorDataset(Xt, yt)
        dl = torch.utils.data.DataLoader(ds, batch_size=256, shuffle=True)
        for _ in range(15):
            for xb, yb in dl:
                opt.zero_grad(); lossf(self.model_(xb), yb).backward(); opt.step()
        self.model_.eval()
        return self

    def _predict(self, X):
        t = self.torch
        with t.no_grad():
            xb = t.tensor(X.to_numpy(), dtype=t.float32).unsqueeze(1)
            return self.model_(xb).numpy().ravel()

REGISTRY = {
    "naive": NaivePersistence,
    "seasonal_naive": SeasonalNaive,
    "ridge": RidgeForecaster,
    "hgb": HistGBForecaster,
    "rf": RandomForestForecaster,
    "arima": ArimaForecaster,
    "lstm": LSTMForecaster,
}

OPTIONAL_DEPS = {"arima": "statsmodels", "lstm": "torch"}


def build(names: List[str]) -> Dict[str, BaseForecaster]:

    out: Dict[str, BaseForecaster] = {}
    for n in names:
        if n not in REGISTRY:
            print(f"[models] unknown model '{n}' - skipping. "
                  f"Known: {sorted(REGISTRY)}")
            continue
        dep = OPTIONAL_DEPS.get(n)
        if dep:
            try:
                __import__(dep)
            except ImportError:
                print(f"[models] '{n}' needs {dep}, which is not installed - skipping. "
                      f"Install it with:  pip install {dep}")
                continue
        out[n] = REGISTRY[n]()
    return out
