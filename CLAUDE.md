# FPL Tool - Project Brief

Personal Fantasy Premier League decision tool built by Shubham Tanna.
Goal: better FPL decisions from free data - projections, squad optimization, transfer planning, captaincy, and a few targeted insights.
Started 16 Nov 2026 (season 2026-27, GW10 current at start).

---

## How to work with Shubham (read first)

- **One section at a time.** Build a section, show the result, stop. Do not start the next section until he approves.
- **Be direct.** No yes-man answers. Push back on flawed logic or unrealistic scope. No filler.
- **Never invent numbers.** Every figure shown comes from data or code that ran. Label estimates as estimates.
- **Build only what is asked.** No extra docs, files or features beyond the current section.
- **Explain in plain words.** He is strong in Python and Excel, beginner in SQL. Explain modelling choices briefly so he learns the method.
- **End every substantive explanation** with a short note on which consulting frameworks shaped it (MECE, hypothesis-driven, 80/20, pyramid principle, etc.) and how.
- **Batch tool calls** where possible. Speed matters, but correctness wins.

---

## Scope

### v1 (build now)
1. Data layer
2. Projections (expected points per player per GW)
3. Optimizer (squad builder, transfer planner, XI/bench/captain)
4. Quick insights (top-manager template, xG-underperformer signal, attack/defence fixture ticker)
5. Streamlit app, deployed to Streamlit Community Cloud from the GitHub repo

### v2 (all built 2 Dec 2026; results under "v2 ..." headings in Phase 2)
- Chip planner: built
- Odds-calibrated team goal expectations: built (football-data.co.uk, no key), accepted at weight 0.75
- Flank-matchup signal: tested as a fixture multiplier (trial 10) and as a buy rule; neither adds value
- Team grade: built (squad vs best possible, ranked against the top 1,000)
- Backtest of Shubham's methods: built, on Model lab

### v3 (much later)
- Public multi-user version on shubhamtanna.in

### Cut (do not build)
- AI chat assistant
- Price-change predictor (thresholds are hidden; low value)
- Full BPS simulator (approximate bonus from BPS/bonus history instead)
- FBref data (blocks automated access)

---

## Verified facts (checked 16 Nov 2026 from bootstrap-static)

Read scoring and rules from `game_config` at runtime. Never hardcode them. Values at check time:

- Goals: GKP 10, DEF 6, MID 5, FWD 4. Assist 3.
- Clean sheet: GKP 4, DEF 4, MID 1, FWD 0. Goals conceded: GKP/DEF -1 (per 2).
- Defensive contribution: 2 pts for DEF, MID, FWD (0 for GKP). Thresholds are NOT in game_config. 2025/26 rules were DEF 10 CBIT, MID/FWD 12 CBIRT - confirm current rules before hardcoding.
- Minutes: 60+ = 2, 1-59 = 1. Saves: 1 per 3. Pen save 5, pen miss -2, YC -1, RC -3, OG -2.
- Squad: 15 players, 2 GKP / 5 DEF / 5 MID / 3 FWD, max 3 per club, budget 1000 (= 100.0m).
- XI: 1 GKP, 3-5 DEF, 2-5 MID, 1-3 FWD.
- Free transfers: up to 4 extra can be banked (max 5). Extra transfers cost 4 points each.
- Selling price: `element_sell_at_purchase_price` is False, so the 50% profit rule applies (sell = purchase price + half of the rise, rounded down).
- Chips: wildcard, freehit, bboost, 3xc - one each in GW1-19 and one each in GW20-38.

---

## Data sources (all free)

### FPL API (primary) - `https://fantasy.premierleague.com/api/`
- `bootstrap-static/` - players (109 fields incl. xG, xA, xGI, xGC, defensive_contribution, CBIT, recoveries, tackles, starts, penalty and set-piece order, ownership, transfers), teams, events, game_config
- `fixtures/` - all fixtures with team difficulty
- `element-summary/{player_id}/` - per-match history and upcoming fixtures
- `event/{gw}/live/` - live GW stats
- `entry/{team_id}/` , `entry/{team_id}/history/`, `entry/{team_id}/transfers/`, `entry/{team_id}/event/{gw}/picks/` - Shubham's team
- `leagues-classic/314/standings/?page_standings=N` - overall league, for the top-manager scan

### Understat - `https://understat.com` (not used)
- Offline ("We will come back soon") on 16 Nov and 2 Dec 2026. Shot maps come from FotMob instead (Step 8).

### Historical FPL data - GitHub `vaastav/Fantasy-Premier-League`
- Past seasons per-GW data for model training and backtests. Its 2026-27 data stops around GW6, so never use it for current data.

### Betting odds - football-data.co.uk (free, no key)
- Market-average pre-match 1X2 and over/under 2.5 odds for every past Premier League match (`/mmz4281/<season>/E0.csv`) and the coming round (`/fixtures.csv`). See "v2 odds-based goal expectations".
- The ODDS_API_KEY in `.env` (SportsGameOdds / OddsPapi idea) is not used. Keys still go only in `.env`, never committed.

### Data etiquette
- Cache every raw response to `data/raw/` with a timestamp. Re-fetch only when stale.
- Rate-limit bulk calls (top-manager scan, element-summary loops) to about 1 request per second.

---

## Repo layout

```
fpl-tool/
  CLAUDE.md
  README.md
  requirements.txt
  .env.example
  .gitignore            # data/raw, .env, .venv, __pycache__
  data/
    raw/                # cached API responses (gitignored)
    processed/          # clean parquet tables
    manual/             # hand-maintained CSVs (e.g. player_side.csv for v2)
  src/fpl/
    ingest/             # fetchers + cache
    model/              # minutes, attack, defence, team ratings, xP
    optimize/           # MILP models + constraint checker
    insights/           # template, signals, tickers
  app/
    streamlit_app.py
  tests/
```

Stack: Python 3.11+, pandas, requests, pyarrow, PuLP (or highspy), streamlit. DuckDB allowed for queries.

---

## Build order (stop for approval after each)

### 0. Setup
venv, requirements, .gitignore, link to Shubham's GitHub repo.
**Check:** one script fetches bootstrap-static and prints current GW and player count.

### 1. Data layer
Fetch + cache + clean. Outputs:
- `players` (one row per player, current snapshot)
- `player_gw` (one row per player per match played, from element-summary history)
- `fixtures` (past and upcoming, with home/away, GW, including doubles and blanks)
- `teams`
- Understat merge: map Understat players to FPL ids. Report match rate and list unmatched players with significant minutes. Do not drop them silently.

**Check:** row counts, no orphan team ids, every upcoming GW has its fixture count (doubles/blanks visible).

### 2. Projections v1 - expected points (xP) per player per GW, next 8 GWs
Break xP into separate parts:
- **Minutes:** P(start) and expected minutes from recent starts/minutes (recency-weighted), injury flags (`chance_of_playing_next_round`, `news`).
- **Team strength:** attack and defence ratings per team from xG for/against, recency-weighted, home/away adjusted. Expected team goals per fixture, then Poisson for clean-sheet and goals-conceded probabilities.
- **Attack:** player xG/90 and xA/90, recency-weighted, shrunk toward a prior (previous season or position average) to handle small samples, times opponent defensive strength.
- **Defensive contribution:** per-90 CBIT/CBIRT distribution, then P(reaching the threshold) per match.
- **GK saves**, **bonus** (bonus per 90 from history), cards (season rate).
- Combine using game_config scoring. Doubles sum both fixtures; blanks = 0.

**Check:** show the top 20 by position for next GW and next 5 GWs. Report correlation of last GW's projections against actual points (report it, don't tune to it).

### 3. Optimizer (MILP)
- **a. Squad builder:** best 15 from scratch over a horizon. Budget, 2/5/5/3, max 3 per club, valid XI, captain double. Small weights for bench.
- **b. Transfer planner:** load Shubham's team by FPL ID. Selling prices via the 50% rule (purchase prices from the transfers endpoint). Horizon 1-5 GWs, banking free transfers (max 5), -4 per extra, future GWs weighted down. The free-transfer count may not be public: derive it by replaying transfer history, or let Shubham enter it.
- **c. Weekly picks:** XI, bench order, captain, vice-captain.
- A separate constraint-checker function validates every output.

**Check:** run on Shubham's real team for the current GW. Show the plan and the xP gain versus making no transfers.

### 4. Quick insights
- **Top-manager template:** picks of the top N overall managers (start with N = 1000). Ownership %, captaincy split, effective ownership.
- **Underperformer signal (the Barry method):** attackers with high xGI/90, actual G+A well below xGI, secure or rising minutes, low ownership. A table to review, not an auto-buy.
- **Fixture ticker:** separate attack and defence difficulty for each team, next 6 GWs, from the team ratings (not the official FDR).

### 5. Streamlit app + deploy
Pages: My Team (transfers + captain), Squad Builder, Projections, Template, Signals, Fixtures.
Deploy on Streamlit Community Cloud from the GitHub repo. Shubham links it from shubhamtanna.in later.

---

## Phase 2 (approved by Shubham, 16 Nov 2026)

Sections 0-5 are built. Phase 2 replaces the remaining v1/v2 plan above where they conflict.

### Direction change
- This is a **personal tool for Shubham's own team only**. No public version, no deploy. Run locally with Streamlit.
- Every screen is about his team: his squad, his drafts, candidates to bring in.
- He wants detail, not abstraction: raw FPL (and later Understat) statistics visible in the interface, with the xP breakdown next to them.
- He will not hand-tune the model dials. Dials change only through the backtest (Step 6).
- Superseded by Phase 3: the team ID is typed into the app. No team ID is ever written into the repo.

### Review findings (measured 16 Nov 2026, backtest of GW4-10, 4,672 player-gameweeks)
- Totals are calibrated: 6,206 projected vs 6,394 actual points.
- Clean sheets under-projected: 851 vs 1,066. Defensive contribution under-projected: 400 vs 514. Goals over-projected: 946 vs 864. Assists: 535 vs 495.
- Goalkeepers who start are under-projected: 3.05 vs 3.78 per match.
- Projections are too flat: for GW11 Palmer (9.8m) 3.77, E.Le Fee (5.7m) 4.88. The squad builder starts no midfielder above 6.7m and the planner captains a defender in GW12.
- Edge over a naive baseline is small: correlation among players who played 0.31 vs 0.27 for points-per-game; the model's top 11 averaged 4.55 points vs 4.51.
- The app's Projections caption hardcodes 0.60 / 0.37 (GW10 only). Remove hardcoded results from the UI.
- Injured players with no return date recover 25 points of availability per GW (Saka projected 13.6 xP over GW11-18 while "unknown return date").
- The transfer planner makes a transfer in 4 of 5 weeks for small gains. No lock, ban or transfer cap.
- load_team reads the squad as of the last finished GW; transfers already made for the next GW are not applied.
- No data refresh in the app; st.cache_data never expires. No tests/ folder.

### Step 6 - Backtest harness, projection fixes, defender matchup (BUILD THIS NEXT)

**6a. Historical data.** Load past seasons from GitHub `vaastav/Fantasy-Premier-League` (`data/<season>/gws/merged_gw.csv`). Checked 16 Nov 2026:
- 2023-24, 2024-25 and 2025-26 have per-GW xG and starts for the whole season. 2022-23 has them only from GW16 (corrected 17 Nov 2026): it is used as "last season" for 2023-24, not replayed. 2021-22 and earlier have none: do not use them.
- Only 2025-26 has defensive_contribution. Scoring rules differ by season (defensive-contribution points did not exist before 2025-26): score each season with its own rules, and test the DC part on 2025-26 and 2026-27 only.
- Player ids change every season. Map across seasons with the `code` field, not `id`.

**6b. Harness.** One function replays any past GW: project it using only data from before it, then compare with actual points. Report per season and overall:
- mean absolute error per player
- correlation among players who played
- average actual points of the model's best XI (valid formation, with captain) vs the same from points-per-game
- calibration by component (goals, assists, clean sheets, DC, bonus, saves) and by xP bucket
Save results to data/processed/ so the app can show them.

**6c. Tuning protocol (strict).**
- Tune on 2023-24 and 2024-25. Hold out 2025-26: it is looked at only to accept or reject a change.
- Change one dial at a time. Keep a change only if the hold-out season improves.
- Log every trial (dial, old value, new value, tune result, hold-out result) to a table in the repo.
- Never tune on 2026-27 data. It is the live check.

**6d. Fixes to test through the harness, in this order.**
1. Clean-sheet and goals-conceded bias (check team ratings from player-summed xG vs actual goals conceded; consider a conceded-goals conversion ratio like the one used for goals).
2. Flatness: weight on last season (PRIOR_90S, PREV_SEASON_SHRINK), rate half-life.
3. Goalkeeper under-projection (saves and bonus).
4. Injuries with no return date: replace the +25 per GW timer with something tested or conservative.
5. **Defender matchup (Shubham's signal):** for each club, how many defensive actions opposing DEF/MID/FWD record against it, relative to average. Use it as a fixture multiplier on the DC rate. Keep only if the DC calibration and hold-out error improve.
6. Also test whether Poisson fits the DC count (it may be over-dispersed).

**6e. Optimizer change (Shubham's rule: pick well, roll transfers).** Add a minimum-gain threshold: a transfer is suggested only if it adds more than X xP over the horizon. X is a visible setting, default chosen from the backtest.

**Check for Step 6:** show before/after tables for tune seasons and hold-out, the trial log, and the GW11 top 10 per position before/after. Then stop.

### Step 7 result (built 17 Nov 2026, sections A to H, one commit each)

Run from the project root: `.venv/bin/streamlit run app/streamlit_app.py`. After editing code under `src/` or `app/common.py`, restart the app (page files reload on their own, imported modules do not).

Pages (`app/app_pages/`), shared helpers in `app/common.py`:
- **My team** (sections since 12 Dec 2026: a header with bank, free transfers, squad value and chips left, then a switcher kept in the address as `?view=` with the section's label: Transfer plan (settings in a collapsible panel), Squad, Team grade, Chips (tabs: Recommendation, See the team for a chip, Squad cliff and gain by week), Fixtures; only the open section is computed): loads the entered team, applies transfers already made for the next gameweek, plan with lock / ban / max transfers per gameweek / minimum gain / horizon, refresh-data button, deadline in IST, xP by part for every player, top-1,000 ownership, tickers with his clubs first.
- **Drafts**: unlimited drafts in `data/user/drafts.json` (name, start gameweek, note). Created from a copy of the real team or from the squad builder. Swaps enforce budget, positions and 3-per-club. An edit is stored under the gameweek it takes effect. Comparison with the real team: actual points for played gameweeks, projected points ahead, running difference.
- **Player**: match log, per-90 rates, past seasons, xP by gameweek with its inputs, set pieces, ownership and price trend, record against upcoming opponents (display only), compare mode for 2 to 4 players.
- **Boosts**: output (multiplies goal and assist points) and minutes (replaces chance of starting), in `data/user/boosts.json`. They feed `project(boosts=...)`, so every page uses them; boosted players are marked `[boost]`. Never deleted: cancelling cuts the end gameweek and stamps it. Ended boosts are scored: xP without, xP with, actual.
- **Scout**: xG underperformers, minutes rising, xP per million, fixture swing. Rules and thresholds are printed on the page and live in `src/fpl/insights/signals.py` and `scout.py`. None is backtested.
- **Clubs**: attack against defence ratings, rolling xG for and against, each club's players by xP, defensive actions opponents record against it (display only).
- **Projections**: top 20 per position by part, and the full table.
- **Model lab**: backtest summary, calibration, trial log, dials, threshold backtest. Read-only.

The old Template, Signals, Fixtures and Squad builder pages are gone: ownership is a column, tickers are on My team, signals are in Scout, the squad builder is a way to start a draft.

Method notes:
- The app builds projections live from the data tables (`common.proj`), so boosts apply at once. `projections.parquet` is the no-boost copy the scripts write.
- A past gameweek (draft actuals, boost scoring) is re-projected from the matches before it, without the injury flags of the time, which nobody publishes.
- A draft's actual score is its auto-picked XI with the captain doubled: no automatic substitutions, no chips. The real team's score is FPL's official one minus hits. The two are not like for like.
- Refresh re-fetches prices, news and fixtures every time, and every player's match history (about 12 minutes) only when FPL shows matches the stored data lacks. It does not re-scan the top-1,000 template: run `scripts/build_template.py` (about 17 minutes).
- Tests: `.venv/bin/python -m pytest tests` (team loader, draft rules, boost application).

### Step 7 - original outline (kept for reference)
- My Team: plan with lock / ban / max-transfers / threshold controls; apply transfers already made this GW; refresh-data button; deadline in IST.
- Drafts: unlimited saved draft teams, separate from the real team, each stored with its start GW. Show projected points forward and actual points once played, side by side with the real team.
- Player page: full match-by-match FPL stats, xP breakdown, record vs upcoming opponents (display only), Understat shots when available.
- Scout: each signal as a ranked list of candidates for his team.
- Manual boosts: Shubham enters a multiplier for a player (eye test, new manager). Every boost is logged with date and reason and later scored against actual points.
- Model lab: dials, trial log, backtest results.
- Styling: plain, his site's colours and type through Streamlit theme config.

### Step 8 result (2 Dec 2026): FotMob in place of Understat
Understat was still offline on 2 Dec 2026. Shot maps now come from FotMob's public match pages (`src/fpl/ingest/fotmob.py`): the `__NEXT_DATA__` block of `/match/<id>`, never `/api/` (robots.txt disallows it, and it needs a signed header). The slug address in FotMob's fixture list opens the latest meeting of the two clubs, not that match: always use `/match/<id>`. No official API, so the page layout can change; the daily refresh carries on without shots if FotMob fails.
- Current season: 121 of 121 matches, 540 of 541 shooters matched to FPL (2 by hand in `data/manual/fotmob_player_map.csv`), xG agrees with FPL's at 0.99.
- Past seasons (`src/fpl/backtest/shots.py`, `history_shots.parquet`): clubs matched by kick-off time, players by name then by per-match xG fingerprint; 98-99% of xG matched in 2023-24 to 2025-26.
- FotMob y = 0 is the attacking team's right touchline (checked with Saka, Mbeumo, Doku).
- Trials 10-12 (`scripts/run_shot_trials.py`): zone, long-shot and set-piece matchups as multipliers on goal points. All three rejected (zone and set piece on tune, long shot on hold-out). The multipliers moved goal xP by about 1.5% (zone, box) to 7% (set piece) either way, and made goal-points error no better. They stay in the code, switched off.
- Record against a specific opponent and reverse fixture: not built (display only, and expected to show nothing).

### Step 8 - original outline (Understat signals)
- Zone matchup (left / centre / right), long-shot matchup, team set-piece xG. Each must pass the harness before it enters xP.
- Record vs a specific opponent and reverse fixture: display only unless the harness shows value (expected: none).

### Step 6 result and decisions (17 Nov 2026)

Step 6 is built, approved and pushed (commit e97a49e). Nine trials, two accepted: defensive-action counts use a negative binomial spread (`dc_dist`) and treat a full 90 and an early substitution separately (`dc_minutes_mix`). Overall error is unchanged; defensive-contribution calibration on the hold-out moved from 0.75 to 0.88. The defender-matchup signal failed twice and is off. Full record: `data/processed/trial_log.csv`.

Decisions Shubham has made (do not re-ask):
- Team ID: typed into the app (Phase 3). Locally, `FPL_TEAM_ID` in `.env` may pre-fill the box. Never commit an ID.
- Checked against the FPL site on 17 Nov 2026: 2 free transfers and 2.1m bank for GW11 are correct.
- Drafts and boosts live in `data/user/` (gitignored), with an export button for backup.
- Transfer threshold default 2.0 xP, a visible setting. The backtest could not choose it; it is his rule.
- Flatness is closed. Bucket calibration is fine, and Palmer vs Le Fee reflects this season's xGI with identical minutes. Do not investigate the minutes model. Stop tuning dials. Trials 7 and 8 stay.
- The Step 6 judgement calls are accepted: RMSE as the acceptance yardstick, part-specific fixes judged on their own part, defensive-contribution trials tuned on 2025-26 GW2-19 and accepted on GW20-38.
- An injury with no return date holds FPL's chance flat (untested, cautious).
- Section 5 deploy is cancelled. The app is local only.
- Step 7 is built in one run, sections A to H, without stopping for approval between sections.

### Interface direction (Step 8, 17 Nov 2026) - replaces the shubhamtanna.in look

The shubhamtanna.in look is dropped. The app is dark, football-analytics, colourful and number-first.
- **Theme** (`.streamlit/config.toml`, `app/viz.py`; colours replaced 2 Dec 2026, see Pages): near-black background, panels, text, one accent (cyan `#22D3EE`), green `#2ECC71` / red `#FF4D4F` for good / bad. Sans-serif everywhere (Roboto, chosen because its digits are equal-width), JetBrains Mono for metrics, labels and chart numbers. No serif fonts, no emojis.
- **Charts**: all Plotly, through one shared template (`viz.py`, template "fpl") and `viz.chart()`, which requires a one-line caption saying what to look for. No decorative charts.
- **Club colours**: `data/manual/club_colours.csv` (hand-entered, 20 clubs) read by `src/fpl/colours.py`. No crests or logos (trademarks, public repo): a club is a colour chip with its three-letter code. A dark club colour gets a light outline on chips and pitch cards; in chart series it is lightened until it has 3:1 contrast, which keeps the hue (falling back to the secondary colour would have turned five clubs white). `tests/test_colours.py` checks 20 clubs, valid hex and contrast.
- **Pitch view**: `viz.pitch()` with `common.cards()`. Used on My team (one per planned gameweek) and Drafts (draft and real team side by side).
- **Tables**: `common.show()` / `viz.style()` add club chips, position tags, colour scales, in-cell bars for xP and consistent decimals (1 in summaries, 2 in breakdowns).
- **Pages**: Home, My team, Drafts, Player, Boosts, Scout, Clubs, Projections, Model lab. The root URL opens Home. Home (2 Dec 2026) uses Shubham's portfolio design system (`/Users/shubham/Desktop/Portfolio Website/Design Doc/Shubham Tanna/`) on the tool's dark ground: Playfair Display statements, Newsreader reading text, JetBrains Mono labels, hairline rules, square corners, the 8px red eyebrow square, one red thing per view, first-person copy per its voice.md, arrows not icons. His About block is a strip of the site's paper (#e8e7e2) with links to shubhamtanna.in, LinkedIn, GitHub and the repo. The tool's cyan stays for links into the app. Every figure on Home is read from data files. All pages share the same grammar since 2 Dec 2026: the site's night palette (background #151515, panel #1C1C1B, rule #3A3A38, text #EBEAE5, muted #9D9B95), Playfair Display headings and metric values, a 1.5px rule and red 8px square on every subheader, Newsreader captions, mono labels, square corners (`baseRadius = none`). Body text and tables stay Roboto for equal-width digits; cyan stays the interactive accent.
- **Drafts are scored like for like**: "My team, same method" scores the real squad the way drafts are scored (auto-picked XI from the projection made beforehand, captain doubled, no automatic substitutions, chips or hits). The official score is shown beside it. A draft given a start gameweek that was already played is labelled "uses hindsight".
- **Scout**: clicking a chart point or a table row opens the Player page; there is no separate button. Thresholds accepted as they are.
- **Refresh** has an optional "Also re-scan top 1,000" tick box.

Could not be done in Streamlit:
- A second font inside tables. Tables are drawn on a canvas with the app's one body font, so table numbers are Roboto (equal-width digits), not JetBrains Mono.
- Outlines or rounded chips inside table cells. A table chip is a filled cell, so dark clubs use their lightened colour there.
- Number bars and colour scales in the same cell: xP columns get bars, other key columns get colour scales.

### v2 chip planner (built 2 Dec 2026)
`src/fpl/optimize/chips.py`, shown on My team under "Chips". Chip windows come from bootstrap-static "chips" (saved in `game_rules.json`); played chips from the team's history. Each chip copy is valued in each projected week inside its window, against the no-transfer baseline: Triple Captain = captain's xP, Bench Boost = bench xP, Free Hit = best one-week squad within selling value minus the baseline XI, Wildcard = best squad from that week to the end of the view minus the baseline (weeks past the view not counted). A copy whose window closes inside the view gets a "play it or lose it" note with its best week. Not backtested; doubles and blanks were not yet scheduled when built.
- Chip strategy (12 Dec 2026, replaces the first planner and `chip_plan`): `src/fpl/optimize/chip_strategy.py`, from researched consensus (FPL Scout 7 Dec 2026, Fantasy Football Hub, Fantasy Football Fix, FPL Copilot, FPL Oracle, OneFPL, solver practice). Every gain is against the **free-transfer plan** (`plan_transfers` with default min gain), not "no transfers". Rules (thresholds named at the top of the module, sources' numbers, not fitted, not backtested): Wildcard = replaces 4+ players and more than your free transfers, and +8 over the plan across 5 weeks; squad "cliff" = plan's share of the best possible XI falls 5 points below its run so far; Free Hit = 4+ blanks or fewer than 11 likely starters, and changes 4+ places; Bench Boost = all bench 75%+ to start, plus 2+ bench doubles or 1-2 weeks after a Wildcard (valued on the Wildcard squad); Triple Captain = captain double gameweek and 85%+ to start. `schedule()` picks one chip per gameweek to maximise total gain: a copy whose window closes inside the view is always placed; one whose window stays open is held unless its rule fires. My team shows the recommended plan with reasons and warnings, the squad-share chart, gain by week (with * where a rule fires) and a chip + week picker with the team and pitch. First result on Shubham's team: Free Hit GW15 +5.1, Bench Boost GW19 +14.0 (assumes the plan's transfers fix the bench), second-half chips held (no doubles or blanks in view; best Wildcard +4.4, short of +8). Chip backtest (12 Dec 2026, `src/fpl/backtest/chips.py`, `scripts/backtest_chips.py`, results `data/processed/chip_backtest_weeks.csv` / `_plays.csv`): one simulated manager per season (model's best squad at GW2, planner's transfers each week, actual points, current chip windows, no 50% sell rule, no injury flags, no autosubs). Totals over 2023-24 to 2025-26 vs no chips (6,367): calendar +113, xP-only +236, research rules +236, hybrid (xP-only for first-half chips, rules for second-half) +268. Hybrid was proposed from the tune seasons' half splits, then failed on tune (4,496 vs 4,569) though better on hold-out (2,139 vs 2,034): rejected; the app keeps mode "rules". Path noise is about ±90 points a season (2024-25 H2 identical rules, 1,157 vs 1,244 from different H1 squads), larger than the differences between strategies, so the backtest cannot separate rules, xP-only and hybrid. What it does show: model-timed chips beat no chips in every season, and beat the calendar over the three seasons (+123) but not in every season. Free Hit chip points: rules +80, xP-only +46, calendar -13. Shown on Model lab under "Chip timing backtest". A run takes ~15 min per (season, strategy) on 6 cores; each saves to `data/processed/chip_backtest/` (gitignored) so reruns skip finished ones. `models._solve` now retries a timed-out solve with 4x the time.
- Bug fixed 12 Dec 2026: the app's `common._proj` built projections from a hand-written table list without `odds`, so from 2 to 12 Dec every app page (hosted too) ran without the accepted odds blend, while scripts, `projections.parquet` and the backtest had it. It now uses `pipeline.TABLES`; `tests/test_app_tables.py` guards it.

### v2 backtest of Shubham's methods (2 Dec 2026)
`src/fpl/backtest/methods.py`, `scripts/backtest_methods.py`, results in `data/processed/methods_backtest.csv`. Rules applied every gameweek with data before it, 2023-24 to 2025-26, 95% intervals by resampling gameweeks.
- Barry (signals.py rule, 308 player-weeks, 59 players): +1.81 points over the next 5 GWs vs all secure attackers (0.65 to 3.02), +0.68 vs the FDR pick (-0.53 to 2.00), +0.26 vs high-xGI low-owned attackers who are NOT underperforming (-0.98 to 1.61). Ownership rises about 1 point of % more than control (significant); price no different. Read: the rule finds good attackers, but the "goals are due" part adds nothing measurable. The gain came almost all from 2024-25.
- Zone (in-form, 60%+ of shots from one half, opponent concedes top-third xG from that half; 444 picks): +0.66 points next match vs other in-form sided players (0.20 to 1.10), -0.20 vs FDR 2 or less (-1.09 to 0.54), +0.01 vs opponents weak on the other side only (-0.68 to 0.75). Read: a weak defence helps; which flank it is weak on does not. Thirds were replaced by halves because no player takes a third of his xG from a wide third.
- Neither beats the official FDR. Display only; nothing enters xP.

### v2 team grade (built 2 Dec 2026)
`src/fpl/insights/grade.py`, on My team under "Team grade" (3, 5 or 8 weeks). Squad xP = best XI + captain from the 15 each week, no transfers. Shown: share of the best squad the optimizer builds within selling value + bank; rank among the stored top-1,000 squads (Free Hit squads dropped, budgets not adjusted); grade A top 10% / B next 20% / C next 30% / D next 20% / E rest (judgement call, chosen by Shubham's pick of "squad vs best possible"); XI gap by position; best like-for-like affordable swap per player. Not backtested.

### v2 odds-based goal expectations (built 2 Dec 2026)
`src/fpl/ingest/odds.py`: football-data.co.uk (free, no key) market-average pre-match odds (1X2 and over/under 2.5), margin removed, converted to home/away expected goals by fitting two independent Poissons. Clubs matched by kick-off date. Live: `odds.parquet` for the coming round only (fixtures.csv), refreshed in `pipeline.refresh`; started matches are dropped. Dial `odds_weight` blends odds into lam_for / lam_against: trial 13 tested 0.25-1.0 and accepted 0.75 (hold-out RMSE 1.9522 to 1.9482, correlation 0.295 to 0.303, clean-sheet projected/actual 1.066 to 1.035). Live 2026-27 check: correlation 0.297 to 0.312, best XI 55.7 to 59.4. Hold-out best XI moved 59.6 to 59.5, and goals are now over-projected 1.05 (was 1.02). The ODDS_API_KEY in .env is not used. `scripts/run_odds_trials.py` rebuilds `history_odds.parquet` and the trial.

## Phase 3 - public portfolio project (decided 1 Dec 2026)

Replaces "personal tool, no deploy" from Phase 2. The app is public and hosted on Streamlit Community Cloud.
- **Team ID** is typed into a box at the top of every page (`common.team_box`), shared through `st.session_state` and kept in the address as `?team=<id>`. Never write a team ID into the repo. Locally, `FPL_TEAM_ID` in `.env` may pre-fill the box; the hosted app never sets it.
- **APP_MODE** (`src/fpl/config.py`): `local` (default) or `public` (set in the hosted app's Streamlit secrets). Public: drafts and boosts live in the visitor's session only (`SessionStore`), with Download / Upload JSON; no Refresh button; the header shows "Data updated ... IST" from `data/processed/data_built_at.json`.
- **Caching**: team loads are cached per team ID. Anything built from projections is keyed by `data_stamp()`, which includes a hash of the visitor's boosts, so visitors never see each other's boosts or plans.
- **The app starts from committed files only**: scoring and squad rules come from `data/processed/game_rules.json` (written by the pipeline from bootstrap-static), not a live call.
- **Daily refresh**: `.github/workflows/refresh-data.yml` runs `scripts/scheduled_refresh.py` at 10:00 IST and commits `data/processed/` and `data/manual/` when they change. Top-1,000 picks are stored with running numbers in place of team IDs.
- **Python**: tested on 3.12 (what the workflow uses; choose it on Streamlit Cloud) and 3.15 locally. PuLP 4.2 needs 3.12 or newer.
- Personal wording is removed from the app and docstrings, except the Model lab section "Scouting methods (Shubham's methods)", which names him and describes his two methods (his request, 2 Dec 2026). Git history was not rewritten, so older commits still contain team IDs.

## Shubham's methods (encode as signals, test later)

1. **Form x zone matchup (v2):** an in-form player facing a team that is weak in his zone (e.g. a right winger vs a weak left side). Needs:
   - `data/manual/player_side.csv` - side/zone for the 40-60 realistic picks, tagged by hand
   - team weakness by channel (left/centre/right) from Understat shot coordinates conceded, last 6 matches
   - Caveat: shot location only approximates where an attack came from (a cross from the right often ends in a central shot). State this wherever the signal is shown.
2. **xG underperformer + secure minutes + low ownership (v1):** buy before goals, price and ownership catch up. Example: Thierno Barry (Everton), owned since GW1 of 2026-27.
3. **More methods to come.** Shubham will write them as explicit rules ("buy when X and Y").

He reports doing well above average in FPL. Methods 1 and 2 were backtested on 2 Dec 2026 (see "v2 backtest of Shubham's methods"). The v2 backtest compares each method against the official FDR baseline on past seasons. Never claim a method works until that test has run.

---

## Portfolio integration (2 Dec 2026)

The tool is a project on shubhamtanna.in: https://shubhamtanna.in/work/fpl-tool (Tier 2 short page, origin personal, rank 4.5, section Analytics & ML).
- **Site code**: GitHub `ShubhamTanna/shubhamtanna-site` (Next.js on Vercel, content in YAML), cloned at `~/Desktop/Projects/shubhamtanna-site`. Its own rules are in its README.md, EDITING.md, DESIGN.md and AGENTS.md; follow them there. Vercel builds a preview for every PR and deploys `main` to the live site.
- **The page's content**: `content/projects/fpl-tool.yaml` in the site repo (card, answer, stats, problem, what I did, story, chart spec, demo and code links). Every number must be in this repo's `portfolio/facts.md`.
- **This repo's `portfolio/`** follows the site's import layout: `facts.md` (all figures with sources, snapshot 2 Dec 2026), `chart-1.csv` (best-XI gap per season), `screens/` + `screens.csv` (four screenshots from `docs/`). To change the page's numbers, chart or screenshots: edit `portfolio/` here, push, then in the site repo run `npm run import -- ../fpl-tool fpl-tool`, build, and open a PR. The site's importer lists fpl-tool in its SOURCES, so `npm run import -- --all ..` includes it.
- **Snapshot numbers on the page** (+10.0, 3 of 13, 675, 83,035, the method results) do not update by themselves. Re-run the backtest scripts, update `portfolio/facts.md` and the YAML together, then re-import.
- **Merged PRs on the site repo**: #4 FPL Tool card and page; #5 Next.js 16.4.3 → 16.4.6 plus `npm audit fix` for build tools (`npm audit` 0 vulnerabilities); #6 Bridge and Waterfall charts in `src/components/Charts.tsx` build running totals in loops (fixes 2 react-hooks/immutability lint errors, identical SVG on Aur Sunao). `npm run lint` and `npm run build` are clean on `main`.
- **Tooling on this Mac**: Node.js installed with Homebrew on 2 Dec 2026 for the site (`brew uninstall node` removes it). The site's `npm run qa` needs Playwright, which is not installed, so pages were checked by hand at desktop and phone width.
- **README screenshots** (`docs/*.png`) were taken in APP_MODE=public so no team ID shows, via Chrome's debugging port (headless `--screenshot` captures Streamlit blank). The default page lives at the root URL, not `/home`.

## Open items
- Hosted app: https://tanna-fpl-tool.streamlit.app/ (deployed by Shubham; he confirmed on 2 Dec 2026 that it works, including team loads from FPL). The daily refresh workflow ran green the same day (first run started by hand). Free hosting sleeps when idle: the first visit takes ~30 s.
- Transfers already made for the next gameweek: the handling is covered by tests on made-up data only. No pending transfer existed on 17 Nov 2026, so it has not been seen working on the real team. Check it the first time a transfer is made before a deadline.
- The top-1,000 template is re-scanned by the daily workflow once per finished gameweek; the app's button only does it locally when ticked.
- The Scout rules and the optimizer settings (DECAY, bench weights, FT_VALUE, MIN_GAIN) are judgement calls with no backtest behind them.
- Understat still offline on 2 Dec 2026; FotMob replaced it (Step 8).
- Defensive-contribution thresholds: DEF 10 CBIT and MID 12 CBIRT confirmed from GW1-10 data (16 Nov 2026). FWD 12 is still an assumption: the data only narrows it to 11-16.
