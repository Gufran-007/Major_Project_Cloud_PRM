"""
fill_midterm.py - fills the five empty tables in the Mid-term report.

Run it from the folder that holds run.py:

    python fill_midterm.py
    python fill_midterm.py --dir outputs

IMPORTANT: --ablation re-runs the main experiment and rewrites
results_summary.csv, including its timing columns, which vary a little between
runs. If your Phase-III tables are already written from that file, send the
ablation to a different folder and point --ablation-csv at it, so the two
reports keep quoting the same numbers.

Needs, in the output folder:
  results_summary.csv      - tables 1, 3, 4   (written by: run.py --config ...)
  results_by_segment.csv   - table 2          (same run)
  results_per_machine.csv  - table 2 segment counts
  results_ablation.csv     - table 5          (run.py --config ... --ablation)

Anything with no data behind it prints [not run] rather than a guess.
Output also goes to midterm_tables.md.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PRETTY = {"naive": "Naive persistence", "seasonal_naive": "Seasonal naive",
          "arima": "ARIMA", "ridge": "Ridge regression",
          "hgb": "Gradient boosting", "lstm": "LSTM", "gru": "GRU"}
ORDER = ["naive", "seasonal_naive", "arima", "ridge", "hgb", "lstm", "gru"]
BUDGET_MS = 300_000.0
NA = "[not run]"


def f(v, nd=4):
    return NA if v is None or pd.isna(v) else f"{v:.{nd}f}"


def table(title, header, rows, note=None):
    print(f"\n### {title}")
    if note:
        print(f"_{note}_")
    print()
    print("| " + " | ".join(header) + " |")
    print("|" + "|".join("---" for _ in header) + "|")
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")


def load(d, name):
    p = d / name
    if not p.exists():
        return None
    df = pd.read_csv(p)
    return df if not df.empty else None


class Tee:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")

    def write(self, s):
        sys.__stdout__.write(s)
        self.f.write(s)

    def flush(self):
        sys.__stdout__.flush()
        self.f.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="outputs")
    ap.add_argument("--ablation-csv", default=None,
                    help="path to results_ablation.csv if it lives elsewhere - "
                         "use this so an ablation run cannot overwrite the "
                         "results_summary.csv your Phase-III tables came from")
    args = ap.parse_args()
    d = Path(args.dir).resolve()
    out = d.parent / "midterm_tables.md"
    sys.stdout = Tee(out)

    s = load(d, "results_summary.csv")
    seg = load(d, "results_by_segment.csv")
    pm = load(d, "results_per_machine.csv")
    if args.ablation_csv:
        ap_ = Path(args.ablation_csv)
        abl = pd.read_csv(ap_) if ap_.exists() else None
    else:
        abl = load(d, "results_ablation.csv")

    print(f"# Mid-term report tables, filled from {d}")
    print()
    for label, df, src in [("results_summary.csv", s, "run.py --config config/default.yaml"),
                           ("results_by_segment.csv", seg, "same run"),
                           ("results_per_machine.csv", pm, "same run"),
                           ("results_ablation.csv", abl,
                            "run.py --config config/default.yaml --ablation")]:
        print(f"- {label}: {'found' if df is not None else 'MISSING  ->  ' + src}")

    have = set(s["model"]) if s is not None else set()
    by = s.set_index("model") if s is not None else None

    def row(m, cols):
        if m not in have:
            return [NA] * len(cols)
        r = by.loc[m]
        return [r.get(c, float("nan")) for c in cols]

    # ---------------- Table 1: forecast accuracy ----------------
    rows = []
    for m in ORDER:
        if m not in have:
            rows.append([PRETTY[m], NA, NA, NA, NA, NA, NA])
            continue
        r = by.loc[m]
        sk = r.get("skill_pooled_pct", r.get("skill_vs_naive_pct_mean"))
        skill = "0.0 (reference)" if m == "naive" else f(sk, 2)
        rows.append([PRETTY[m], f(r["MAE_mean"]), f(r["RMSE_mean"]),
                     f(r.get("sMAPE_pct_mean"), 2), f(r["R2_mean"], 3),
                     f(r["under_rate_pct_mean"], 1), skill])
    table("Mid-term Table 1 - Forecast accuracy, pooled across machines",
          ["Model", "MAE", "RMSE", "sMAPE %", "R2", "Under-pred. rate %",
           "Skill vs naive %"], rows,
          note="means across machines; source: results_summary.csv")

    # ---------------- Table 2: per segment ----------------
    if seg is not None:
        counts = {}
        if pm is not None and "segment" in pm.columns:
            counts = (pm.drop_duplicates("machine")
                        .groupby("segment")["machine"].nunique().to_dict())
        piv = seg.pivot_table(index="model", columns="segment", values="MAE")
        rows = []
        for m in ["naive", "arima", "ridge", "hgb", "lstm"]:
            if m not in piv.index:
                rows.append([PRETTY[m], NA, NA, NA, NA, NA])
                continue
            r = piv.loc[m]
            cells = [PRETTY[m]]
            skills = []
            for segname in ("predictable", "volatile"):
                cells.append(f(r.get(segname)))
            for segname in ("predictable", "volatile"):
                base = piv.loc["naive"].get(segname) if "naive" in piv.index else None
                v = r.get(segname)
                if base and not pd.isna(base) and not pd.isna(v):
                    skills.append("0.0" if m == "naive"
                                  else f"{(1 - v / base) * 100:+.2f}")
                else:
                    skills.append(NA)
            cells += skills
            cells.append(" / ".join(f"{counts.get(k, '?')}" for k in
                                    ("predictable", "volatile")))
            rows.append(cells)
        table("Mid-term Table 2 - Accuracy by predictability segment",
              ["Model", "MAE (predictable)", "MAE (volatile)",
               "Skill % (predictable)", "Skill % (volatile)",
               "n machines (predictable / volatile)"], rows,
              note="machines split at the median naive MAE; skill computed "
                   "within each segment; source: results_by_segment.csv")
    else:
        print("\n### Mid-term Table 2 - results_by_segment.csv missing")

    # ---------------- Table 3: policy driven by each model ----------------
    rows = []
    for m in ["naive", "arima", "ridge", "hgb", "lstm"]:
        if m not in have:
            rows.append([PRETTY[m], NA, NA, NA, NA])
            continue
        r = by.loc[m]
        rows.append([PRETTY[m], f(r["sla_violation_pct_mean"], 2),
                     f(r["mean_utilisation_pct_mean"], 2),
                     f(r["unmet_demand_total_mean"], 1),
                     f(r["mean_margin_mean"], 3)])
    table("Mid-term Table 3 - One fixed policy, each model driving it",
          ["Model driving the policy", "SLA violation %",
           "Effective utilisation %", "Unmet demand (total)", "Mean margin"],
          rows, note="margin rule and policy held constant at k = 1.5; "
                     "source: results_summary.csv")

    # ---------------- Table 4: computational cost ----------------
    rows = []
    for m in ["naive", "arima", "ridge", "hgb", "lstm"]:
        if m not in have:
            rows.append([PRETTY[m], NA, NA, NA])
            continue
        r = by.loc[m]
        inf = r.get("predict_ms_per_row_mean")
        verdict = NA
        if not pd.isna(inf):
            share = inf * 10_000 / BUDGET_MS * 100
            verdict = (f"{'Yes' if share < 100 else 'No'} - {share:.2f}% of the "
                       f"interval at 10,000 machines")
        rows.append([PRETTY[m], f(r.get("fit_seconds_mean"), 3), f(inf), verdict])
    table("Mid-term Table 4 - Training and inference cost",
          ["Model", "Training time (s)", "Inference (ms per row)",
           "Deployable within a 5-min interval?"], rows,
          note="a 5-minute interval is 300,000 ms")

    # ---------------- Table 5: feature-group ablation ----------------
    labels = {"none (full set)": "None (full feature set)",
              "lag": "Lagged utilisation", "roll": "Rolling statistics",
              "cal": "Calendar variables", "cross": "Cross-resource ratios"}
    order5 = ["none (full set)", "lag", "roll", "cal", "cross"]
    if abl is None:
        table("Mid-term Table 5 - Feature-group ablation",
              ["Feature group removed", "MAE", "Change vs full set",
               "Interpretation"],
              [[labels[k], NA, NA, NA] for k in order5],
              note="NO DATA: run  python run.py --config config/default.yaml "
                   "--ablation  to produce results_ablation.csv")
    else:
        base = abl[abl["dropped_group"].str.startswith("none")]["MAE"]
        base = float(base.iloc[0]) if len(base) else None
        rows = []
        for k in order5:
            hit = abl[abl["dropped_group"] == k]
            if not len(hit):
                rows.append([labels[k], NA, NA, NA])
                continue
            mae = float(hit["MAE"].iloc[0])
            if k.startswith("none"):
                rows.append([labels[k], f(mae), "reference", "-"])
                continue
            delta = (mae - base) / base * 100 if base else None
            if delta is None:
                interp = NA
            elif delta > 2:
                interp = "the group earns its place"
            elif delta > 0.5:
                interp = "a small but real contribution"
            elif delta > -0.5:
                interp = "no measurable contribution"
            else:
                interp = "removing it HELPS - the group was adding noise"
            rows.append([labels[k], f(mae),
                         f"{delta:+.2f}%" if delta is not None else NA, interp])
        table("Mid-term Table 5 - Feature-group ablation",
              ["Feature group removed", "MAE", "Change vs full set",
               "Interpretation"], rows,
              note="one model (gradient boosting) throughout, so the comparison "
                   "is of feature sets and not of models; "
                   "source: results_ablation.csv")

    print()
    print("---")
    print("Cells reading [not run] have no data behind them. Leave them empty "
          "in the report and say in the text why, or delete the row. Do not "
          "fill them by hand.")
    sys.stdout.flush()
    sys.__stdout__.write(f"\nAlso saved to {out}\n")


if __name__ == "__main__":
    main()
