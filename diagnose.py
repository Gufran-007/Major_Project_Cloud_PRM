"""
diagnose.py - works out why the Bitbrains run misbehaved.

    python diagnose.py --dir outputs_bitbrains

Checks three things, in the order they are likely to be wrong:
  1. the raw traces   - timestamps, sampling interval, how idle each machine is
  2. the per-machine results - which machines are dragging the averages
  3. ridge specifically - train/test distribution shift and feature scaling
"""
from __future__ import annotations
import argparse, sys
from pathlib import Path
import numpy as np, pandas as pd

from src.config import Config
from src import data as data_mod, features as feat_mod
from src.splits import chronological_split, scale


def hr(t): print("\n" + "=" * 70); print(" " + t); print("=" * 70)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="outputs_bitbrains")
    ap.add_argument("--config", default="config/bitbrains.yaml")
    a = ap.parse_args()
    cfg = Config.load(a.config)
    out = Path(a.dir)

    # ---------- 1. raw traces -----------------------------------------
    hr("1. RAW TRACES")
    folder = Path(cfg.data_dir)
    files = sorted(folder.glob("*.csv"))[: cfg.n_machines]
    print(f"folder: {folder}   files picked: {[f.name for f in files]}")
    print("(selection is lexicographic, so 1, 10, 100 ... not 1 to 12)\n")
    bad_ts = False
    for f in files[:4]:
        df = pd.read_csv(f, sep=";")
        df.columns = [c.strip() for c in df.columns]
        ts = pd.to_datetime(df.iloc[:, 0], unit="s")
        gap = ts.diff().dt.total_seconds().median()
        cpu = pd.to_numeric(df.get("CPU usage [%]"), errors="coerce")
        idle = (cpu < 1).mean() * 100 if cpu is not None else float("nan")
        ok = 2000 <= ts.min().year <= 2030
        bad_ts |= not ok
        print(f"  {f.name:10s} rows {len(df):6d}  {ts.min().date()} -> {ts.max().date()} "
              f" median gap {gap:6.0f}s  {'OK' if ok else '*** TIMESTAMPS WRONG ***'}")
        print(f"             CPU%: mean {cpu.mean():8.3f}  std {cpu.std():8.3f}  "
              f"max {cpu.max():9.2f}  rows under 1%: {idle:5.1f}%")
    if bad_ts:
        print("\n  >>> Timestamps do not parse as seconds. The loader assumes seconds "
              "despite the [ms] header. Stop here and fix src/data.py.")

    # ---------- 2. per-machine results --------------------------------
    hr("2. PER-MACHINE RESULTS - who is dragging the averages")
    pmf = out / "results_per_machine.csv"
    if not pmf.exists():
        print(f"  {pmf} not found"); return
    pm = pd.read_csv(pmf)
    piv = pm.pivot_table(index="machine", columns="model", values="MAE")
    piv["worst"] = piv.max(axis=1)
    print(piv.sort_values("worst", ascending=False).round(3).to_string())
    print("\n  share of each model's total MAE contributed by its worst machine:")
    for m in pm["model"].unique():
        s = pm[pm.model == m]["MAE"]
        print(f"    {m:15s} worst {s.max():10.3f}   median {s.median():8.3f}   "
              f"worst/median {s.max()/max(s.median(),1e-9):8.1f}x")

    # ---------- 3. ridge -----------------------------------------------
    hr("3. RIDGE - distribution shift and feature scale")
    if "ridge" not in set(pm["model"]):
        print("  ridge not in results"); return
    worst = pm[pm.model == "ridge"].sort_values("MAE", ascending=False)["machine"].iloc[0]
    print(f"worst machine for ridge: {worst}\n")
    machines = data_mod.load_dataset(cfg)
    mdf = machines[str(worst)] if str(worst) in machines else machines[worst]
    X, y, _ = feat_mod.build_features(mdf, cfg)
    raw = chronological_split(X, y, cfg)
    sp = scale(raw)
    for nm, s in (("train", raw.y_train), ("val", raw.y_val), ("test", raw.y_test)):
        v = s.to_numpy()
        print(f"  target {nm:5s} n {len(v):5d}  mean {v.mean():9.3f}  std {v.std():9.3f}  "
              f"min {v.min():8.3f}  max {v.max():9.3f}")
    zmax = np.abs(sp.X_test.to_numpy()).max()
    nearzero = (raw.X_train.std(axis=0) < 1e-8).sum()
    print(f"\n  largest |scaled value| in the test features : {zmax:,.1f}")
    print(f"  train columns with ~zero variance            : {nearzero} of {raw.X_train.shape[1]}")
    print("\n  reading:")
    print("   - target std much larger in test than train  -> distribution shift; "
          "ridge extrapolates and blows up")
    print("   - largest scaled value in the hundreds or more -> a train column was "
          "almost constant, so dividing by its std exploded the test rows")
    print("   - neither -> the problem is upstream, in cleaning or resampling")


if __name__ == "__main__":
    main()
