# FPL Tool

Expected points, transfer plans, chip timing and a team grade for any Fantasy Premier League team, built only from free data.
Enter your FPL team ID and it projects every player for the next eight gameweeks, plans your transfers with an optimizer, and backtests every model change on three past seasons before keeping it.

**Hosted app:** https://tanna-fpl-tool.streamlit.app/

![Home: where to start, with the numbers the tool rests on](docs/home.png)

| | |
|---|---|
| ![Projections: top 20 per position, split by where the points come from](docs/projections.png) | ![Scout: chances against returns](docs/scout.png) |
| ![Clubs: attack against defence](docs/clubs.png) | ![Model lab: every backtest and trial](docs/model-lab.png) |

Not affiliated with the Premier League or Fantasy Premier League. Clubs are shown as colour chips with their three-letter code; no crests or logos are used.

## What it does

| Page | Needs a team ID | What it answers |
|---|---|---|
| Home | no | Where to start: a five-step first visit, what each page answers, how the model works, and who built it. |
| My team | yes | Five sections. **Transfer plan:** which transfers to make over the next 1-5 gameweeks, the XI, bench and captain each week (lock, ban, a cap on transfers per week, a minimum gain per transfer). **Squad:** where each player's xP comes from. **Team grade:** your squad against the best possible and the top 1,000. **Chips:** when to play each chip and the team it would field. **Fixtures:** attack and defence tickers. |
| Drafts | yes | How alternative squads would compare with yours, scored the same way, actual points so far and projected points ahead. |
| Player | no | Everything on one player, or 2 to 4 side by side: match log, shot map, per-90 rates, percentiles in his position, xP by part. |
| Boosts | no | Your own adjustment to a player (more goals, surer minutes), applied everywhere and scored once it ends. |
| Scout | no | Underperformers, rising minutes, value, differentials, fixture swings. |
| Clubs | no | Attack and defence ratings, form in xG, each club's players. |
| Projections | no | xP for every player, split into its nine parts. |
| Model lab | no | How the projections did on past seasons, every trial (kept or not), and the backtest of two scouting methods. |

Your team ID is the number after `/entry/` in the address of your Points page on the FPL site. It stays in the page address (`?team=<id>`) so you can bookmark your view. On the hosted app, drafts and boosts are kept only in your browser tab; use Download and Upload to keep them between visits.

## How expected points (xP) are built

Each player's xP for a fixture is the sum of nine parts, each estimated on its own and scored with the points FPL publishes in its game settings. A double gameweek adds both fixtures; a blank scores zero.

1. **Appearance.** The chance he starts, comes on, and plays 60 minutes, from his recent matches with the latest weighing most (half-life 3 matches), times FPL's injury flag. An injury with no return date keeps FPL's chance flat rather than assuming a recovery.
2. **Goals.** His xG per 90, mixed with last season's rate (itself pulled toward the position average), times how much easier or harder this opponent is than his club's average fixture, times the league's goals per xG.
3. **Assists.** The same method on xA, scaled by the league's FPL assists per xA, because FPL credits more assists than xA counts.
4. **Clean sheet.** Team ratings give the expected goals each club scores and concedes in each fixture. For the coming round, these are blended (75 / 25) with the expected goals implied by bookmaker odds for the result and over / under 2.5 goals. The chance of conceding none follows from a Poisson distribution.
5. **Goals conceded.** The same expected goals against, as the expected number of 2-goal steps conceded.
6. **Saves.** A goalkeeper's saves per 90, scaled by how many chances the opponent creates, in steps of three.
7. **Defensive contribution.** His defensive actions per 90 and the chance of reaching the threshold (10 for defenders, 12 for midfielders and forwards). The count varies more than a Poisson distribution allows, so a negative binomial is used, and a full 90 is treated apart from an early substitution.
8. **Bonus.** His bonus points per 90 from this season and last.
9. **Cards.** His yellow and red cards per 90, as negative points.

Team ratings come from xG for and against, recent matches weighing more and pulled toward league average because a season starts with few matches. Every tunable number lives in `src/fpl/model/dials.py` and changes only through the backtest.

## How the optimizer works

The squad builder and transfer planner are mixed-integer linear programs (PuLP with the HiGHS solver). They choose yes/no decisions (own a player, start him, captain him, buy, sell) to maximise xP under the game's rules: budget, 2/5/5/3 positions, at most three per club, a valid formation, free transfers that roll over up to five, and 4 points per extra transfer. Later gameweeks count 10% less each, bench players count a little, and every transfer must add more than a minimum gain (default 2 xP over the plan) so the planner rolls transfers instead of chasing small edges. Selling prices follow FPL's rule: purchase price plus half of any rise, rounded down. A separate rule checker replays every plan and squad and fails it if any rule is broken.

## How chips are planned

Every chip is measured against your free-transfer plan (the planner's best moves with your free transfers), not against doing nothing: a chip only earns what ordinary transfers could not. The rules come from the published consensus (the official FPL Scout, Fantasy Football Hub, Fantasy Football Fix, FPL Copilot, FPL Oracle, OneFPL, and how solver tools value chips):

| Chip | Recommended when |
|---|---|
| Wildcard | it replaces 4 or more players, more than your free transfers could, and gains at least 8 points over your plan across five weeks. A squad "cliff", where your share of the best possible XI drops suddenly, marks the week. |
| Free Hit | 4 or more of your players have no fixture, or you cannot field 11 likely starters, and it changes at least 4 places. |
| Bench Boost | all four bench players are at least 75% likely to start, and either two of them have a double gameweek or it comes one or two weeks after a Wildcard (then it is valued on the Wildcard squad). |
| Triple Captain | your captain has a double gameweek and is at least 85% likely to start. |

One chip per gameweek. A chip whose window closes inside the eight-week view goes in its best week; one whose window stays open is held unless its rule fires. For any chip and week, My team shows the team it would field, the players out and in, and the score with and without it.

## Backtest

Each past gameweek is projected using only the matches before it, then compared with what happened. Dials were tuned on 2023-24 and 2024-25, accepted or rejected on 2025-26, and the current season was never used for tuning. Of thirteen trials, three were accepted: two for defensive contribution, and blending bookmaker odds into the coming round's expected goals. Shot-location matchups (channel, long shots, set pieces) were tested and rejected. Injury flags from past gameweeks are not published, so regular starters are over-projected in every replay.

| Season | Role | Player-gameweeks | RMSE | Correlation, players who played: model | Same: points per game | Best XI points per GW: model | Same: points per game |
|---|---|---:|---:|---:|---:|---:|---:|
| 2023-24 | tune | 28,084 | 1.956 | 0.351 | 0.245 | 67.4 | 56.5 |
| 2024-25 | tune | 26,303 | 1.933 | 0.363 | 0.283 | 71.5 | 59.1 |
| 2025-26 | hold-out | 28,648 | 1.948 | 0.303 | 0.223 | 59.5 | 52.6 |
| 2026-27 (GW2-12) | live | 7,976 | 2.073 | 0.312 | 0.233 | 59.4 | 43.3 |

"Best XI" is the actual points of the eleven players each method ranks highest (valid formation, captain doubled, no budget), averaged per gameweek. Points per game is the naive baseline: each player's average so far.

Calibration across the three past seasons (83,035 player-gameweeks):

| xP bucket | Player-gameweeks | Average xP | Average actual |
|---|---:|---:|---:|
| <1 | 48,841 | 0.14 | 0.19 |
| 1-2 | 11,592 | 1.49 | 1.45 |
| 2-3 | 11,330 | 2.50 | 2.31 |
| 3-4 | 7,809 | 3.42 | 3.32 |
| 4-5 | 2,420 | 4.38 | 4.17 |
| 5-6 | 598 | 5.39 | 4.98 |
| 6+ | 445 | 7.31 | 7.31 |

| Part | Projected points | Actual points | Projected / actual |
|---|---:|---:|---:|
| Appearance | 56,083 | 56,388 | 0.99 |
| Goals | 16,171 | 15,463 | 1.05 |
| Assists | 9,042 | 8,781 | 1.03 |
| Clean sheet | 14,052 | 13,161 | 1.07 |
| Goals conceded | -5,389 | -5,700 | 0.95 |
| Saves | 1,443 | 1,491 | 0.97 |
| Defensive contribution | 2,451 | 2,784 | 0.88 |
| Bonus | 7,330 | 7,060 | 1.04 |
| Cards | -4,893 | -4,903 | 1.00 |

Defensive contribution only exists from 2025-26, so its row covers that season alone. The full record, including every trial, is on the Model lab page and in `data/processed/`.

**Chip timing.** One simulated manager per season starts with the model's best squad at GW2, makes the planner's transfers each week using only earlier matches, and scores what actually happened; only the chip timing differs.

| Strategy | Points, 2023-24 to 2025-26 | Over no chips |
|---|---:|---:|
| No chips | 6,367 | |
| Calendar (each chip late in its window) | 6,480 | +113 |
| Best projected week | 6,603 | +236 |
| Research rules (used in the app) | 6,603 | +236 |
| Hybrid (best week in the first half, rules in the second) | 6,635 | +268 |

Model-timed chips beat no chips in every season. Between the model-based strategies the order changes from season to season: the same second-half rules scored 1,157 and 1,244 in 2024-25 after different first halves, so path noise (about 90 points a season) is larger than the gaps. The hybrid was worse on the two tuning seasons and better on the hold-out, so it was rejected and the app keeps the research rules.

## Data

- **FPL API** (`fantasy.premierleague.com/api`): players, fixtures, every player's match history, rules and scoring, the entered team, and the top 1,000 overall managers' squads. Requests are cached and spaced at least one second apart.
- **Bookmaker odds** from [football-data.co.uk](https://www.football-data.co.uk) (free): market-average odds for the result and over / under 2.5 goals, for every past match and the coming round.
- **Shot maps** from FotMob's public match pages: every shot's position, xG and phase of play, shown on the Player page and used in the backtest.
- **Past seasons** from [vaastav/Fantasy-Premier-League](https://github.com/vaastav/Fantasy-Premier-League) for the backtest, matched across seasons by FPL's player `code`.

Not used: Understat (offline when this was built). The top-1,000 manager squads are stored without their team IDs.

## Known limits

- Projections rest on few matches early in a season; small differences between players are noise.
- The model beats points per game in every season tested, but by a modest margin: correlation 0.30-0.36 against 0.22-0.28.
- Odds are published only for the coming round, so weeks after it use team ratings alone.
- Selling prices and the free-transfer count are not published by FPL; the app derives both and they can be off.
- Past injury flags are not available, so backtests cannot test the injury handling.
- FotMob has no official API: shot maps are read from its public match pages and stop if it changes their layout (the rest of the tool carries on).
- FPL may refuse requests from some cloud servers. If it does, the pages that need a team ID show a message; the rest still work.
- The scout rules and optimizer weights are judgement calls that have not been backtested. The chip rules come from published practice; the backtest shows model-timed chips help but cannot separate one timing rule from another.

## Run it locally

Python 3.12 or newer.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app/streamlit_app.py
```

Optional: copy `.env.example` to `.env` and set `FPL_TEAM_ID` to pre-fill the team ID box. Locally, drafts and boosts are saved in `data/user/` (not committed), and My team has a Refresh data button.

Rebuild from the command line:

```
.venv/bin/python scripts/scheduled_refresh.py   # data, projections, and the top-1,000 scan after a gameweek
.venv/bin/python scripts/backtest.py            # backtest results
.venv/bin/python scripts/run_trials.py          # tuning trials and the trial log
.venv/bin/python scripts/backtest_chips.py      # chip timing, 3 seasons x 5 strategies (about an hour)
.venv/bin/python scripts/backtest_methods.py    # the two scouting methods
.venv/bin/python -m pytest tests
```

## Daily refresh

`.github/workflows/refresh-data.yml` runs every day at 10:00 IST and on demand. It runs `scripts/scheduled_refresh.py` with the raw-response cache from earlier runs, so a quiet day makes only a few requests. When new matches have finished it re-reads every player's match history, and once per finished gameweek it re-scans the top 1,000 managers. It commits `data/processed/` and `data/manual/` only if they changed; the hosted app reads them and shows when the data was last updated.

## Settings

| Setting | Where | Effect |
|---|---|---|
| `APP_MODE` | Streamlit secrets or environment | `public` on the hosted app: no refresh button, drafts and boosts kept per visitor. Default `local`. |
| `FPL_TEAM_ID` | `.env`, local only | Pre-fills the team ID box. |

## Design

The look follows the design system of [shubhamtanna.in](https://shubhamtanna.in) on a dark ground: Playfair Display headings and figures, Newsreader for reading text, JetBrains Mono for labels, hairline rules, square corners, and red used once per view. Tables keep Roboto because its digits are equal-width. Clubs are colour chips with their three-letter code.

## Built by

Shubham Tanna. A personal project: I play FPL and wanted my decisions to rest on numbers I could check.
[Portfolio](https://shubhamtanna.in) · [LinkedIn](https://www.linkedin.com/in/shubhamtanna/) · [GitHub](https://github.com/ShubhamTanna)

## Licence

MIT. See [LICENSE](LICENSE).
