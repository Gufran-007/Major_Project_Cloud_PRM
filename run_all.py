"""
run_all.py - runs every Bitbrains experiment the reports need, in order.

    python run_all.py

Restartable: a step whose output already exists is skipped, so if something
fails you can fix it and run the same command again.

What it does, and why in this order:
  1  main + policy        full model list, into outputs_bitbrains/
  2  ablation             into outputs_bitbrains/out_abl/   (never overwrites step 1)
  3  window sweep x5      into outputs_bitbrains/out_w{12,24,48,96,192}/
  4  time_policy.py       the two allocation rows of the cost table
  5  fill_tables.py       Phase-III / final-report tables
     fill_midterm.py      mid-term tables

ARIMA runs only in step 1. Steps 2 and 3 do not need it - the ablation and the
residual-window sweep are both driven by gradient boosting - and leaving it out
of seven runs is most of the time saved.
"""
from __future__ import annotations

import subprocess, sys, time
from pathlib import Path

PY = sys.executable
BASE = Path("config/bitbrains.yaml")
OUT = Path("outputs_bitbrains")
SWEEP = [12, 24, 48, 96, 192]
FAST = "naive,seasonal_naive,ridge,hgb"      # no arima


def write_config(name: str, out_dir: str, window: int | None = None) -> Path:
    lines, seen_out, seen_win = [], False, False
    for ln in BASE.read_text().splitlines():
        s = ln.strip()
        if s.startswith("output_dir:"):
            lines.append(f'output_dir: "{out_dir}"'); seen_out = True
        elif window is not None and s.startswith("residual_window:"):
            lines.append(f"residual_window: {window}"); seen_win = True
        else:
            lines.append(ln)
    if not seen_out:
        lines.append(f'output_dir: "{out_dir}"')
    if window is not None and not seen_win:
        lines.append(f"residual_window: {window}")
    p = Path("config") / name
    p.write_text("\n".join(lines) + "\n")
    return p


def run(cmd: list[str], label: str, produces: Path) -> bool:
    if produces.exists():
        print(f"  SKIP  {label}  ({produces} already there)")
        return True
    print(f"\n>>> {label}")
    print("    " + " ".join(cmd))
    t0 = time.time()
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print(f"    FAILED after {time.time()-t0:.0f}s. Fix it and run run_all.py again.")
        return False
    print(f"    done in {time.time()-t0:.0f}s")
    return True


def main():
    if not BASE.exists():
        print(f"{BASE} not found. Copy it from Major-Project\\bitbrains_fix\\ first.")
        return 1

    # 1 - main experiment + policy comparison, with ARIMA
    if not run([PY, "run.py", "--config", str(BASE), "--policy"],
               "1/5  main + policy (with ARIMA)",
               OUT / "results_policy_per_machine.csv"):
        return 1

    # 2 - ablation, its own folder so step 1's summary is untouched
    cfg = write_config("bb_abl.yaml", f"{OUT.as_posix()}/out_abl")
    if not run([PY, "run.py", "--config", str(cfg), "--ablation", "--models", FAST],
               "2/5  feature-group ablation",
               OUT / "out_abl" / "results_ablation.csv"):
        return 1

    # 3 - residual-window sweep
    for i, w in enumerate(SWEEP, 1):
        cfg = write_config(f"bb_w{w}.yaml", f"{OUT.as_posix()}/out_w{w}", window=w)
        if not run([PY, "run.py", "--config", str(cfg), "--policy", "--models", FAST],
                   f"3/5  window sweep {i} of {len(SWEEP)}  (residual_window = {w})",
                   OUT / f"out_w{w}" / "results_policy_per_machine.csv"):
            return 1

    # 4 - allocation-layer timing
    run([PY, "time_policy.py", "--config", str(BASE)],
        "4/5  allocation timing", Path("timing_policy.csv"))

    # 5 - build the tables
    print("\n>>> 5/5  building the tables")
    subprocess.run([PY, "fill_tables.py", "--root", str(OUT),
                    "--main", str(OUT)])   # pin the default run; out_w48
                                           # has the same window and would
                                           # otherwise win the tie-break
    subprocess.run([PY, "fill_midterm.py", "--dir", str(OUT),
                    "--ablation-csv", str(OUT / "out_abl" / "results_ablation.csv")])

    print("\n" + "=" * 68)
    print(" ALL DONE. Send these three:")
    print(f"   {OUT / 'report_tables.md'}")
    print("   midterm_tables.md")
    print("   timing_policy.csv")
    print("=" * 68)
    return 0


if __name__ == "__main__":
    sys.exit(main())
