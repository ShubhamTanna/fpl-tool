"""v2: test bookmaker-implied expected goals (football-data.co.uk) through the harness.

Writes data/processed/history_odds.parquet (each past fixture's odds and implied expected
goals), then tests odds_weight on the Step 6 protocol: tune on 2023-24 and 2024-25, accept only
if the 2025-26 hold-out improves. The odds change several parts at once (clean sheets, goals
conceded, goals, assists, saves), so the yardstick is total RMSE; clean-sheet calibration is
printed alongside. Appends to data/processed/trial_log.csv (rerunning replaces these rows).
"""
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fpl.backtest.harness import HOLDOUT, LIVE, TUNE, load_history  # noqa: E402
from fpl.backtest.trials import Lab, log_frame, run_trial, score  # noqa: E402
from fpl.ingest import odds  # noqa: E402
from fpl.model.dials import DIALS  # noqa: E402
from fpl.model.scoring import load_scoring  # noqa: E402

PROC = ROOT / "data" / "processed"
LOG = PROC / "trial_log.csv"


def build_history_odds(history: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for s in TUNE + [HOLDOUT, LIVE]:   # the live season is stored for the live check only, never tuned on
        h = history[(history.season == s) & history.was_home].drop_duplicates("fixture_id")
        fx = h.rename(columns={"team_id": "team_h", "opponent_team_id": "team_a"})[
            ["fixture_id", "team_h", "team_a", "kickoff_time"]]
        o = odds.match_fixtures(odds.implied_goals(odds.season_odds(s)), fx).assign(season=s)
        print(f"{s}: {len(o)} matches with odds, {o.fixture_id.notna().sum()} matched to fixtures", flush=True)
        parts.append(o.dropna(subset=["fixture_id"]))
    out = pd.concat(parts, ignore_index=True).astype({"fixture_id": int})
    out.to_parquet(PROC / "history_odds.parquet", index=False)
    return out


def main():
    history = load_history()
    build_history_odds(history)
    old = pd.read_csv(LOG)
    log = old[old.dial != "odds_weight"].to_dict("records")
    lab = Lab(history, load_scoring())
    tune, hold = [(s, 2, 38) for s in TUNE], [(HOLDOUT, 2, 38)]
    # start from no odds, whatever the current default is, so reruns reproduce the trial
    dials = run_trial(lab, log, replace(DIALS, odds_weight=0.0), "odds_weight", [0.25, 0.5, 0.75, 1.0], tune, hold)
    log_frame(log).to_csv(LOG, index=False)
    print("\nodds_weight", "tune RMSE", "tune corr", "hold RMSE", "hold corr", "hold CS proj/actual", "hold CS RMSE")
    for w in [0.0, 0.25, 0.5, 0.75, 1.0]:
        d = replace(DIALS, odds_weight=w)
        t, h = score(lab.rows(d, tune)), score(lab.rows(d, hold), "cs")
        print(w, round(t["rmse"], 4), round(t["corr"], 4), round(h["rmse"], 4), round(h["corr"], 4),
              round(h["part_ratio"], 3), round(h["part_rmse"], 4), flush=True)
    print("\nFinal odds_weight:", dials.odds_weight)


if __name__ == "__main__":
    main()
