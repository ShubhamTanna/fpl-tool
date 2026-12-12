"""Backtest of chip strategies: one simulated manager per season, four ways of playing chips.

The manager starts at GW2 with the model's best squad for GW2-6 (100.0m), then every week makes
the transfer planner's moves (5-week horizon not needed: the planner sees the same 8 weeks as the
app) using only matches before that week, and scores the points that actually happened. Chip
strategies differ only in when chips are played:
  rules     chip_strategy.evaluate as in the app (hold a chip unless its rule fires or it expires)
  xp        the same evaluation without the hold rules: each chip in its best projected week
  calendar  each chip late in its window (WC 16, FH 17, TC 18, BB 19; second half 35-38)
  hybrid    "xp" for first-half chips, "rules" for second-half chips
  none      no chips (reference)

Simplifications, the same for every strategy:
  - current chip rules (two of each, halves split at GW19/20) in every season
  - prices: buy and sell at the current price (no 50% rule); free transfers roll up to 5; -4 a hit
  - no injury flags (not published for past weeks) and no automatic substitutions
  - fixtures are the ones actually played, so doubles and blanks are known 8 weeks ahead, a little
    earlier than FPL announces some of them
"""
import pandas as pd

from ..model.xp import project
from ..optimize import chip_strategy as cs
from ..optimize.chips import available
from ..optimize.models import build_squad, plan_transfers
from ..optimize.rules import load_rules
from .harness import season_data, tables_for

VIEW = 8
CALENDAR = {("wildcard", 19): 16, ("freehit", 19): 17, ("3xc", 19): 18, ("bboost", 19): 19,
            ("wildcard", 38): 35, ("freehit", 38): 36, ("3xc", 38): 37, ("bboost", 38): 38}


def _week_inputs(sd, gw, squad, last_seen):
    tables = tables_for(sd, gw)
    proj, _ = project(tables, as_of_gw=gw - 1, horizon=VIEW, use_availability=False,
                      scoring=sd["scoring"], dc_threshold=sd["dc_threshold"])
    players = tables["players"].assign(status="a")
    missing = [i for i in squad if i not in set(players.player_id)]          # left the league: keep so it can be sold
    if missing:
        players = pd.concat([players, last_seen.loc[last_seen.player_id.isin(missing)]], ignore_index=True)
    return proj, players.drop_duplicates("player_id")


def simulate(history: pd.DataFrame, season: str, scoring: dict, strategy: str, windows: list[dict],
             first_gw: int = 2, last_gw: int = 38, progress=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(one row per gameweek, one row per chip played)."""
    sd = season_data(history, season, scoring)
    rules = load_rules()
    actual = sd["rows"].groupby(["player_id", "gw"]).total_points.sum()
    seen = sd["rows"].sort_values("gw").drop_duplicates("player_id", keep="last")
    last_seen = seen[["player_id", "web_name", "position", "team", "team_id"]].assign(now_cost=seen.value, status="a")

    proj, players = _week_inputs(sd, first_gw, [], last_seen)
    start = build_squad(proj, players, rules, list(range(first_gw, first_gw + 5)), budget=rules.budget)
    squad, bank, ft, used = start["squad"], rules.budget - start["cost"], 1, {}
    weeks, plays = [], []

    def pts(i, g):
        return float(actual.get((i, g), 0.0))

    for gw in range(first_gw, last_gw + 1):
        proj, players = _week_inputs(sd, gw, squad, last_seen)
        gws = sorted(int(g) for g in proj.gw.unique())
        price = players.set_index("player_id").now_cost
        team = {"squad": squad, "bank": bank, "free_transfers": ft, "sell_price": {i: int(price[i]) for i in squad}}
        copies = available(windows, used, gw)
        chip, ev = None, None
        if strategy in ("rules", "xp", "hybrid") and not copies.empty:
            ev = cs.evaluate(team, proj, players, rules, gws, copies, mode=strategy)
            chip = next((r["chip"] for r in ev["rows"] if r["play"] == gw), None)
            plan_gw = ev["plan"][gw]
        else:
            plan_gw = plan_transfers(team, proj, players, rules, gws)["gws"][0]
            if strategy == "calendar":
                chip = next((c.chip for _, c in copies.iterrows() if CALENDAR.get((c.chip, int(c.stop_gw))) == gw), None)

        hits, pick, keep_squad = plan_gw["hits"], plan_gw, None
        if chip == "wildcard":
            wc = ev["weekly"][gw]["wildcard"] if ev else None
            if wc is None:
                b = build_squad(proj, players, rules, gws[:cs.WC_WINDOW], budget=bank + sum(team["sell_price"].values()))
                wc = {"squad": b["squad"], "pick": b["gws"][0], "cost": b["cost"]}
            budget = bank + sum(team["sell_price"].values())
            squad, bank, pick, hits = wc["squad"], budget - wc["cost"], wc["pick"], 0
        elif chip == "freehit":
            fh = ev["weekly"][gw]["freehit"]["pick"] if ev else \
                build_squad(proj, players, rules, [gw], budget=bank + sum(team["sell_price"].values()))["gws"][0]
            pick, hits, keep_squad = fh, 0, squad
        else:
            n_in = len(plan_gw["transfers_in"])
            squad, bank = plan_gw["squad"], plan_gw["bank"]
            ft = min(rules.max_free_transfers, ft - min(n_in, ft) + 1)
        if chip in ("wildcard", "freehit"):
            ft = ft                                   # chip weeks leave the free-transfer count unchanged
        xi_pts = sum(pts(i, gw) for i in pick["xi"])
        cap = pts(pick["captain"], gw)
        bench = sum(pts(i, gw) for i in pick["bench"])
        score = xi_pts + cap * (2 if chip == "3xc" else 1) + (bench if chip == "bboost" else 0) - rules.hit_cost * hits
        chip_pts = {"3xc": cap, "bboost": bench}.get(chip)
        if chip == "freehit":                         # against the planned squad's own XI that week
            chip_pts = xi_pts + cap - (sum(pts(i, gw) for i in plan_gw["xi"]) + pts(plan_gw["captain"], gw))
        if chip:
            used[gw] = chip
            plays.append({"season": season, "strategy": strategy, "gw": gw, "chip": chip,
                          "chip_points": chip_pts, "double": int((proj[(proj.gw == gw)].n_fixtures >= 2).any()),
                          "blank_players": int(sum(actual.get((i, gw)) is None for i in (keep_squad or squad)))})
        if keep_squad is not None:
            squad = keep_squad
        weeks.append({"season": season, "strategy": strategy, "gw": gw, "chip": chip or "", "points": score,
                      "hits": hits})
        if progress:
            progress(season, strategy, gw)
    return pd.DataFrame(weeks), pd.DataFrame(plays)
