# FPL Tool: facts for the portfolio page

Every number on shubhamtanna.in/work/fpl-tool comes from this file. Snapshot: 2 Dec 2026 (data after GW12).
Sources are files in this repo; rerun the named script to reproduce.

## What it is
- Personal project, solo. Built Nov to Dec 2026. Python, pandas, PuLP (HiGHS), Streamlit, GitHub Actions.
- Live app: https://tanna-fpl-tool.streamlit.app/ (Streamlit Community Cloud; sleeps when idle, ~30 s to wake).
- Code: https://github.com/ShubhamTanna/fpl-tool
- 675 players projected for the next 8 gameweeks (data/processed/players.parquet, GW13-20 at snapshot).
- 9 pages: Home, My team, Drafts, Player, Boosts, Scout, Clubs, Projections, Model lab.
- Free data only: FPL API, football-data.co.uk odds, FotMob shot maps, vaastav/Fantasy-Premier-League past seasons.
- Data refreshes daily at 10:00 IST by GitHub Actions (.github/workflows/refresh-data.yml).
- 45 automated tests (tests/, `pytest`).

## Backtest (data/processed/backtest_summary.parquet, scripts/backtest.py, model "after")
Each past gameweek projected from earlier matches only. Tune 2023-24 and 2024-25, hold-out 2025-26, live 2026-27 never tuned on.
| Season | Role | Player-gameweeks | Corr. model | Corr. points-per-game | Best XI model | Best XI points-per-game | Gap |
|---|---|---:|---:|---:|---:|---:|---:|
| 2023-24 | tune | 28,084 | 0.351 | 0.245 | 67.4 | 56.5 | 10.8 |
| 2024-25 | tune | 26,303 | 0.363 | 0.283 | 71.5 | 59.1 | 12.4 |
| 2025-26 | hold-out | 28,648 | 0.303 | 0.223 | 59.5 | 52.6 | 6.8 |
| 2026-27 GW2-12 | live | 7,976 | 0.312 | 0.233 | 59.4 | 43.3 | 16.1 |
| 2023-24 to 2025-26 | all past | 83,035 | 0.340 | 0.252 | 66.1 | 56.1 | 10.0 |
- Best XI = actual points per gameweek of the 11 players each method ranks highest (valid formation, captain doubled, no budget).
- Correlation = with actual points, players who played.

## Trials (data/processed/trial_log.csv)
- 13 model changes tested; 3 kept (defensive-action spread, defensive-action minutes split, bookmaker odds blend at 0.75).
- Odds blend, hold-out 2025-26: error (RMSE) 1.9522 → 1.9482, correlation 0.295 → 0.303, clean sheets projected/actual 1.066 → 1.035.
- Shot-location matchups (channel, long shots, set pieces): rejected.

## Shubham's own scouting rules (data/processed/methods_backtest.csv, scripts/backtest_methods.py)
2023-24 to 2025-26, 95% intervals from resampling gameweeks.
- xG underperformer: 308 picks. +1.81 points over the next 5 GWs vs all secure attackers (0.65 to 3.02); +0.68 vs the FDR pick (-0.53 to 2.00); +0.26 vs high-xGI attackers who were not underperforming (-0.98 to 1.61).
- Form x flank matchup: 444 picks. +0.66 points next match vs other in-form players (0.20 to 1.10); -0.20 vs the FDR pick (-1.09 to 0.54); +0.01 vs opponents weak on the other flank (-0.68 to 0.75).
- Neither beat the official fixture difficulty (FDR).
- Thierno Barry (Everton) was bought on the xG-underperformer rule in GW1 of 2026-27 (CLAUDE.md, "Shubham's methods").
