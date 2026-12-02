from __future__ import annotations

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd

from .config import Config
from . import synthetic

BITBRAINS_COLUMNS = {
    "Timestamp [ms]": "timestamp",
    "CPU usage [%]": "cpu_usage_pct",
    "Memory usage [KB]": "mem_usage_kb",
    "Memory capacity provisioned [KB]": "mem_prov_kb",
    "Disk read throughput [KB/s]": "disk_read_kbps",
    "Disk write throughput [KB/s]": "disk_write_kbps",
    "Network received throughput [KB/s]": "net_rx_kbps",
    "Network transmitted throughput [KB/s]": "net_tx_kbps",
}


def _load_bitbrains_file(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";")
    df.columns = [c.strip() for c in df.columns]
    df = df.rename(columns=BITBRAINS_COLUMNS)

    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s")

    if "mem_usage_kb" in df and "mem_prov_kb" in df:
        prov = df["mem_prov_kb"].replace(0, np.nan)
        df["mem_usage_pct"] = (df["mem_usage_kb"] / prov * 100).clip(0, 100)
    df["disk_kbps"] = df.get("disk_read_kbps", 0) + df.get("disk_write_kbps", 0)
    df["net_kbps"] = df.get("net_rx_kbps", 0) + df.get("net_tx_kbps", 0)
    return df


def clean_and_resample(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:

    out = (df.set_index("timestamp")
             .sort_index()
             .resample(cfg.resample_rule)
             .mean(numeric_only=True))

    target = cfg.target
    missing = out[target].isna()

    run_id = (missing != missing.shift()).cumsum()
    run_len = missing.groupby(run_id).transform("size")
    long_gap = missing & (run_len > cfg.max_gap_intervals)

    out = out.interpolate(method="time", limit_direction="both")
    out["is_valid"] = ~long_gap

    n_bad = int((~out["is_valid"]).sum())
    if n_bad:
        print(f"    flagged {n_bad} intervals inside long gaps (excluded from scoring)")
    return out


def _rank_by_activity(files, cfg) -> list:

    scores = []
    for f in files[: cfg.scan_limit]:
        try:
            df = pd.read_csv(f, sep=";", usecols=lambda c: "CPU usage [%]" in c)
            v = pd.to_numeric(df[df.columns[0]], errors="coerce").dropna()
            if len(v) < 500:
                continue
            share = float((v > cfg.min_active_pct).mean())
            if share < cfg.min_active_share:
                continue
            scores.append((float(v.mean()), share, f.name, f))
        except Exception:
            continue
    scores.sort(reverse=True)
    chosen = [t[3] for t in scores[: cfg.n_machines]]
    print(f"[data] scanned {min(len(files), cfg.scan_limit)} files; {len(scores)} passed "
          f"the activity filter (above {cfg.min_active_pct}% in at least "
          f"{cfg.min_active_share:.0%} of intervals); keeping the busiest {len(chosen)}")
    for mean_v, share, name, _ in scores[: cfg.n_machines]:
        print(f"       {name:12s} mean {mean_v:7.3f}%   active {share:6.1%}")
    if not chosen:
        raise RuntimeError(
            "No machine passed the activity filter. Lower min_active_share or "
            "min_active_pct, or raise scan_limit.")
    return chosen


def load_dataset(cfg: Config) -> Dict[str, pd.DataFrame]:

    if cfg.use_synthetic:
        print(f"[data] generating {cfg.n_machines} synthetic machines "
              f"(set use_synthetic: false in the config to use real traces)")
        raw = synthetic.make_dataset(cfg.n_machines, seed=cfg.seed)
    else:
        folder = Path(cfg.data_dir)
        if not folder.exists():
            raise FileNotFoundError(
                f"{folder} not found. Download the Bitbrains traces from "
                "http://gwa.ewi.tudelft.nl/datasets/gwa-t-12-bitbrains and point "
                "data_dir at the fastStorage folder, or set use_synthetic: true."
            )
        all_files = sorted(folder.glob("*.csv"))
        if not all_files:
            raise FileNotFoundError(f"No .csv files inside {folder}")
        if getattr(cfg, "select_busiest", False):
            files = _rank_by_activity(all_files, cfg)
        else:
            files = all_files[: cfg.n_machines]
        print(f"[data] loading {len(files)} Bitbrains traces from {folder}")
        raw = {f.stem: _load_bitbrains_file(f) for f in files}

    cleaned = {}
    for name, df in raw.items():
        print(f"  - {name}")
        cleaned[name] = clean_and_resample(df, cfg)
    return cleaned
