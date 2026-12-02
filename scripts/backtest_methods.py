"""Backtest Shubham's methods (xG underperformer, form x zone matchup) on 2023-24 to 2025-26.

Rules and baselines: src/fpl/backtest/methods.py. Writes data/processed/methods_backtest.csv.
Needs history_gw.parquet and history_shots.parquet (scripts/run_shot_trials.py builds the latter).
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fpl.backtest import methods  # noqa: E402

P = ROOT / "data" / "processed"

if __name__ == "__main__":
    res, barry, zone = methods.run(pd.read_parquet(P / "history_gw.parquet"), pd.read_parquet(P / "history_shots.parquet"))
    pd.set_option("display.width", 250, "display.max_columns", 20)
    print(res.round(2).to_string(index=False))
