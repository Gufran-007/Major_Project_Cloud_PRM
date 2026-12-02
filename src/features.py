from __future__ import annotations

from typing import List, Tuple

import numpy as np
import pandas as pd

from .config import Config

RESOURCES = ["cpu_usage_pct", "mem_usage_pct", "disk_kbps", "net_kbps"]


def build_features(df: pd.DataFrame, cfg: Config) -> Tuple[pd.DataFrame, pd.Series, List[str]]:

    present = [c for c in RESOURCES if c in df.columns]
    X = pd.DataFrame(index=df.index)
    groups: List[str] = []

    def add(name: str, series: pd.Series, group: str):
        X[name] = series
        groups.append(group)

    for col in present:
        for lag in cfg.lags:

            add(f"{col}_lag{lag}", df[col].shift(lag), "lag")

    for col in present:
        for w in cfg.roll_windows:
            r = df[col].rolling(w, min_periods=max(2, w // 3))
            add(f"{col}_rmean{w}", r.mean(), "roll")
            add(f"{col}_rstd{w}",  r.std(),  "roll")
            add(f"{col}_rmax{w}",  r.max(),  "roll")

    if cfg.use_calendar:
        hour = df.index.hour + df.index.minute / 60.0
        add("hour_sin", pd.Series(np.sin(2 * np.pi * hour / 24), index=df.index), "cal")
        add("hour_cos", pd.Series(np.cos(2 * np.pi * hour / 24), index=df.index), "cal")
        dow = df.index.dayofweek
        add("dow_sin", pd.Series(np.sin(2 * np.pi * dow / 7), index=df.index), "cal")
        add("dow_cos", pd.Series(np.cos(2 * np.pi * dow / 7), index=df.index), "cal")
        add("is_weekend", pd.Series((dow >= 5).astype(float), index=df.index), "cal")

    if cfg.use_cross_resource and {"cpu_usage_pct", "mem_usage_pct"} <= set(present):
        add("cpu_mem_ratio",
            (df["cpu_usage_pct"] / df["mem_usage_pct"].replace(0, np.nan)),
            "cross")
    if cfg.use_cross_resource and "disk_kbps" in present and "net_kbps" in present:
        add("io_total", (df["disk_kbps"] + df["net_kbps"]), "cross")

    y = df[cfg.target].shift(-cfg.horizon)

    valid = df["is_valid"] if "is_valid" in df else pd.Series(True, index=df.index)

    target_valid = valid.shift(-cfg.horizon).fillna(False).astype(bool)
    keep = X.notna().all(axis=1) & y.notna() & valid.astype(bool) & target_valid

    return X.loc[keep], y.loc[keep], groups


def select_groups(X: pd.DataFrame, groups: List[str], drop: str | None) -> pd.DataFrame:

    if drop is None:
        return X
    cols = [c for c, g in zip(X.columns, groups) if g != drop]
    return X[cols]
