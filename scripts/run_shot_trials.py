"""Step 8: test the three shot-profile matchups (FotMob shot maps) through the harness.

Starts from the accepted dials (fpl/model/dials.py) and appends trials 10+ to
data/processed/trial_log.csv, with the Step 6 protocol: tune on 2023-24 and 2024-25,
accept only if the 2025-26 hold-out improves. Each signal multiplies goal points only,
so each is judged on goal-points RMSE, and its projected/actual goals ratio must not get worse.

Needs data/processed/history_shots.parquet: built here if missing (about 75 minutes of
FotMob pages on the first run, cached after that).
"""
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fpl.backtest import shots as hist_shots  # noqa: E402
from fpl.backtest.harness import HOLDOUT, TUNE, load_history  # noqa: E402
from fpl.backtest.trials import Lab, log_frame, run_trial  # noqa: E402
from fpl.model.dials import DIALS  # noqa: E402
from fpl.model.scoring import load_scoring  # noqa: E402

LOG = ROOT / "data" / "processed" / "trial_log.csv"
FULL = {"tune": [(s, 2, 38) for s in TUNE], "holdout": [(HOLDOUT, 2, 38)]}
TRIALS = [("zone_matchup", [True], "goals"),
          ("box_matchup", [True], "goals"),
          ("setpiece_matchup", [True], "goals")]


def main():
    history = load_history()
    if not hist_shots.OUT.exists():
        print(hist_shots.build(history).to_string(index=False), flush=True)
    old = pd.read_csv(LOG)
    old = old[~old.dial.isin([t[0] for t in TRIALS])]          # rerunning replaces Step 8 rows
    log = old.to_dict("records")
    # trials 10-12 ran before odds were added: start from no odds so a rerun reproduces them
    lab, dials = Lab(history, load_scoring()), replace(DIALS, odds_weight=0.0)
    for dial, values, part in TRIALS:
        dials = run_trial(lab, log, dials, dial, values, FULL["tune"], FULL["holdout"], part)
        print(f"{dial}: now {getattr(dials, dial)}", flush=True)
    df = log_frame(log)
    df.to_csv(LOG, index=False)
    show = ["trial", "dial", "tune_rmse_old", "tune_rmse_new", "tune_part_rmse_old", "tune_part_rmse_new",
            "tune_part_ratio_old", "tune_part_ratio_new", "holdout_part_rmse_old", "holdout_part_rmse_new",
            "holdout_part_ratio_old", "holdout_part_ratio_new", "decision"]
    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(df[df.dial.isin([t[0] for t in TRIALS])][show].round(5).to_string(index=False))
    print("\nFinal dials:", dials)


if __name__ == "__main__":
    main()
