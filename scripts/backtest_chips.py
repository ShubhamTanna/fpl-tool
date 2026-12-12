"""Backtest the chip strategies on 2023-24, 2024-25 and 2025-26 (see fpl/backtest/chips.py).

Runs every (season, strategy) in parallel and writes data/processed/chip_backtest_weeks.csv and
chip_backtest_plays.csv. About 15 minutes per (season, strategy) for the rule-based ones.
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fpl.backtest.chips import simulate  # noqa: E402
from fpl.backtest.harness import HOLDOUT, TUNE, load_history  # noqa: E402
from fpl.model.scoring import load_scoring  # noqa: E402

P = ROOT / "data" / "processed"
STRATEGIES = ["rules", "xp", "hybrid", "calendar", "none"]


OUT = P / "chip_backtest"


def job(args):
    """One (season, strategy); saved on its own so a rerun skips what is done."""
    import warnings
    warnings.filterwarnings("ignore")
    season, strategy = args
    wf, pf = OUT / f"{season}_{strategy}_weeks.csv", OUT / f"{season}_{strategy}_plays.csv"
    if wf.exists():
        return pd.read_csv(wf), (pd.read_csv(pf) if pf.exists() and pf.stat().st_size > 1 else pd.DataFrame())
    windows = json.load(open(P / "game_rules.json"))["chips"]
    wk, pl = simulate(load_history(), season, load_scoring(), strategy, windows)
    pl.to_csv(pf, index=False)
    wk.to_csv(wf, index=False)
    print(f"finished {season} {strategy}: {wk.points.sum():.0f} points", flush=True)
    return wk, pl


if __name__ == "__main__":
    jobs = [(s, t) for s in TUNE + [HOLDOUT] for t in STRATEGIES]
    jobs.sort(key=lambda j: j[1] in ("none", "calendar"))          # slow ones first
    OUT.mkdir(exist_ok=True)
    with Pool(6) as pool:
        out = pool.map(job, jobs, chunksize=1)
    weeks = pd.concat([w for w, _ in out], ignore_index=True)
    plays = pd.concat([p for _, p in out if len(p)], ignore_index=True)
    weeks.to_csv(P / "chip_backtest_weeks.csv", index=False)
    plays.to_csv(P / "chip_backtest_plays.csv", index=False)
    tot = weeks.pivot_table(index="season", columns="strategy", values="points", aggfunc="sum")
    print(tot.round(0).to_string())
