"""Backtest of Shubham's two written methods on 2023-24, 2024-25 and 2025-26.

Each method is a buy rule applied at every gameweek with only the data before it, then
compared with what the selected players actually did next, against two baselines:
  control   the same pool of players the rule chooses from, not selected by it
  FDR       the official fixture difficulty: players from the same pool with the easiest fixtures

Method 2, xG underperformer (the "Barry method"). Exactly the rule in insights/signals.py
(high xGI/90 for his position, goals + assists at least 1.0 below xGI, secure or rising
minutes, owned by under 10%). Pool: midfielders and forwards with 360+ minutes and secure or
rising minutes. Outcome over the next 5 gameweeks: points, price change, ownership change.
FDR baseline: pool players in the easiest quarter of the next-5 average FDR that week.

Method 1, form x zone matchup. In-form: pool player (4+ starts in the last 5) whose points in
his last 4 matches are in the top quarter of the pool. Sided: at least 60% of his non-penalty
shots this season from one half of the pitch's width (right or left, from his view; 8+ shots).
Weak opponent: the next opponent concedes, per match, xG from shots in that half in the top
third of the league so far (4+ matches). Halves, not thirds: wide-third shots are so poor that
no player gets even a third of his xG from one (checked 2 Dec 2026), so thirds select nobody. Outcome: points in that one next match. Baselines: in-form
wide players whose opponent is not weak there (control), and in-form wide players with FDR 2
or less (FDR).

Past injury flags are not published, so no rule can see them; all groups share that blind spot.
Two further controls test the specific claim: for Barry, high-xGI low-owned pool players who
are NOT underperforming (is it the "goals are due" part, or just good attackers?); for Zone,
in-form sided players facing an opponent weak on the OTHER side only (is it his flank, or a
weak defence in general?).

Differences come with a 95% interval from resampling whole gameweeks (players in the same week
are not independent).
"""
import numpy as np
import pandas as pd
import requests

from ..ingest.cache import HEADERS, PROCESSED_DIR, RAW_DIR
from ..ingest.history import URL
from ..insights import signals

SEASONS = ["2023-24", "2024-25", "2025-26"]
HORIZON = 5


def _fixtures(season: str) -> pd.DataFrame:
    path = RAW_DIR / "vaastav" / season / "fixtures.csv"
    if not path.exists():
        r = requests.get(URL.format(season=season, file="fixtures.csv"), headers=HEADERS, timeout=60)
        r.raise_for_status()
        path.write_bytes(r.content)
    return pd.read_csv(path)


def _season_rows(history: pd.DataFrame, season: str) -> pd.DataFrame:
    h = history[history.season == season].copy()
    raw = pd.read_csv(RAW_DIR / "vaastav" / season / "merged_gw.csv", usecols=["element", "fixture", "selected"])
    raw = raw.rename(columns={"element": "player_id", "fixture": "fixture_id"}).drop_duplicates(["player_id", "fixture_id"])
    h = h.merge(raw, on=["player_id", "fixture_id"], how="left")
    # managers in the game that week: every manager owns 15 players
    per_gw = h.drop_duplicates(["player_id", "gw"]).groupby("gw").selected.sum() / 15
    h["owned_pct"] = 100 * h.selected / h.gw.map(per_gw)
    fx = _fixtures(season)
    fdr = pd.concat([fx[["id", "team_h", "team_h_difficulty"]].set_axis(["fixture_id", "team_id", "fdr"], axis=1),
                     fx[["id", "team_a", "team_a_difficulty"]].set_axis(["fixture_id", "team_id", "fdr"], axis=1)])
    return h.merge(fdr, on=["fixture_id", "team_id"], how="left")


def _players_before(h: pd.DataFrame, g: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(players table shaped like the live one, match rows) from matches before gameweek g."""
    b = h[h.gw < g].sort_values("kickoff_time")
    last = b.groupby("player_id").tail(1).set_index("player_id")
    tot = b.groupby("player_id")[["minutes", "goals_scored", "assists", "expected_goals", "expected_assists"]].sum()
    p = pd.DataFrame({"web_name": last.web_name, "position": last.position, "team": last.team, "team_id": last.team_id,
                      "code": last.code, "now_cost": last.value, "selected_by_percent": last.owned_pct.fillna(0.0),
                      "status": "a"}).join(tot)
    p["expected_goal_involvements"] = p.expected_goals + p.expected_assists
    return p.reset_index(), b


def barry_events(h: pd.DataFrame, season: str) -> pd.DataFrame:
    out = []
    for g in range(6, 39 - HORIZON + 1):
        players, before = _players_before(h, g)
        sig = signals.underperformers(players, before, flagged_only=False)
        pool = sig[sig.secure_or_rising].set_index("player_id")
        if pool.empty:
            continue
        nxt = h[h.gw.between(g, g + HORIZON - 1)]
        pts = nxt.groupby("player_id").total_points.sum()
        end = h[h.gw <= g + HORIZON - 1].sort_values("kickoff_time").groupby("player_id").tail(1).set_index("player_id")
        team_fdr = nxt.drop_duplicates(["team_id", "fixture_id"]).groupby("team_id").fdr.mean()
        e = pd.DataFrame({"season": season, "gw": g, "player_id": pool.index, "web_name": pool.web_name,
                          "price": pool.price, "owned_pct": pool.owned_pct, "flag": pool.flag,
                          "high_xgi": pool.high_xgi, "underperforming": pool.underperforming, "low_owned": pool.low_owned,
                          "pts5": pool.index.map(pts).fillna(0.0)})
        e["price_change"] = (e.player_id.map(end.value) / 10 - e.price).fillna(0.0)
        e["owned_change"] = (e.player_id.map(end.owned_pct) - e.owned_pct).fillna(0.0)
        e["fdr5"] = e.player_id.map(players.set_index("player_id").team_id).map(team_fdr)
        e["easy_fdr"] = e.fdr5 <= e.fdr5.quantile(0.25)
        out.append(e)
    return pd.concat(out, ignore_index=True)


def zone_events(h: pd.DataFrame, shots: pd.DataFrame, season: str) -> pd.DataFrame:
    s = shots[(shots.season == season) & (shots.situation != "Penalty")]
    code_to_id = h.drop_duplicates("code").set_index("code").player_id
    s = s.assign(pid=s.player_id.map(code_to_id), half=np.where(s.y < 34, "right", "left"))
    out = []
    for g in range(6, 39):
        now = h[h.gw == g]
        single = now.groupby("player_id").fixture_id.nunique()
        now = now[now.player_id.map(single) == 1]
        before = h[h.gw < g].sort_values("kickoff_time")
        last5 = before.groupby("player_id").tail(5)
        starts = last5.groupby("player_id").starts.sum()
        form = before.groupby("player_id").tail(4).groupby("player_id").total_points.sum()
        pos = before.groupby("player_id").position.last()
        pool = starts[(starts >= 4) & pos.reindex(starts.index).isin(["MID", "FWD"])].index
        if len(pool) == 0:
            continue
        cut = form.reindex(pool).quantile(0.75)
        inform = [i for i in pool if form.get(i, 0) >= cut]

        sb = s[s.gw < g]
        cnt = sb.groupby(["pid", "half"]).size().unstack(fill_value=0)
        cnt = cnt[cnt.sum(axis=1) >= 8]
        share = cnt.div(cnt.sum(axis=1), axis=0)
        matches = sb.groupby("opp_id").fixture_id.nunique()
        conc = sb.groupby(["opp_id", "half"]).xg.sum().unstack(fill_value=0.0).div(matches, axis=0)
        conc = conc[matches.reindex(conc.index) >= 4]
        weak = {z: set(conc.index[conc[z] >= conc[z].quantile(2 / 3)]) for z in ("left", "right") if z in conc}

        row = now.drop_duplicates("player_id").set_index("player_id")
        for i in inform:
            if i not in row.index or i not in share.index:
                continue
            sh = share.loc[i]
            side = max(("left", "right"), key=lambda z: sh.get(z, 0.0))
            if sh.get(side, 0.0) < 0.60:
                continue
            r = row.loc[i]
            out.append({"season": season, "gw": g, "player_id": i, "web_name": r.web_name, "side": side,
                        "opp_weak": r.opponent_team_id in weak.get(side, set()),
                        "opp_weak_other": r.opponent_team_id in weak.get("left" if side == "right" else "right", set()),
                        "fdr": r.fdr,
                        "pts1": float(h[(h.gw == g) & (h.player_id == i)].total_points.sum())})
    return pd.DataFrame(out)


def diff_ci(a: pd.DataFrame, b: pd.DataFrame, col: str, n: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    """Mean of a[col] minus mean of b[col], with a 95% interval from resampling (season, gw) weeks."""
    rng = np.random.default_rng(seed)
    weeks = pd.concat([a[["season", "gw"]], b[["season", "gw"]]]).drop_duplicates().to_numpy()
    ga = a.groupby(["season", "gw"])[col].agg(["sum", "count"])
    gb = b.groupby(["season", "gw"])[col].agg(["sum", "count"])
    keys = [tuple(w) for w in weeks]
    A = ga.reindex(keys).fillna(0.0).to_numpy()
    B = gb.reindex(keys).fillna(0.0).to_numpy()
    est = A[:, 0].sum() / A[:, 1].sum() - B[:, 0].sum() / B[:, 1].sum()
    idx = rng.integers(0, len(keys), size=(n, len(keys)))
    sa, ca, sb, cb = A[idx, 0].sum(1), A[idx, 1].sum(1), B[idx, 0].sum(1), B[idx, 1].sum(1)
    boot = sa / np.maximum(ca, 1) - sb / np.maximum(cb, 1)
    return float(est), float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))


def run(history: pd.DataFrame, shots: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    barry, zone = [], []
    for season in SEASONS:
        h = _season_rows(history, season)
        barry.append(barry_events(h, season))
        zone.append(zone_events(h, shots, season))
    barry, zone = pd.concat(barry, ignore_index=True), pd.concat(zone, ignore_index=True)
    rows = []
    for season in SEASONS + ["all"]:
        b = barry if season == "all" else barry[barry.season == season]
        z = zone if season == "all" else zone[zone.season == season]
        groups = {
            ("Barry", "points next 5 GWs", "vs control"): (b[b.flag], b[~b.flag], "pts5"),
            ("Barry", "points next 5 GWs", "vs FDR pick"): (b[b.flag], b[b.easy_fdr & ~b.flag], "pts5"),
            ("Barry", "points next 5 GWs", "vs high xGI, not underperforming"):
                (b[b.flag], b[b.high_xgi & ~b.underperforming & b.low_owned], "pts5"),
            ("Barry", "price change (m)", "vs control"): (b[b.flag], b[~b.flag], "price_change"),
            ("Barry", "ownership change (pts of %)", "vs control"): (b[b.flag], b[~b.flag], "owned_change"),
            ("Zone", "points next match", "vs control"): (z[z.opp_weak], z[~z.opp_weak], "pts1"),
            ("Zone", "points next match", "vs opponent weak on the other side"):
                (z[z.opp_weak & ~z.opp_weak_other], z[z.opp_weak_other & ~z.opp_weak], "pts1"),
            ("Zone", "points next match", "vs FDR pick"): (z[z.opp_weak], z[(z.fdr <= 2) & ~z.opp_weak], "pts1"),
        }
        for (method, outcome, base), (a, c, col) in groups.items():
            if len(a) == 0 or len(c) == 0:
                continue
            d, lo, hi = diff_ci(a, c, col)
            rows.append({"season": season, "method": method, "outcome": outcome, "baseline": base,
                         "picks": len(a), "baseline_n": len(c), "method_mean": a[col].mean(),
                         "baseline_mean": c[col].mean(), "difference": d, "ci_low": lo, "ci_high": hi})
    res = pd.DataFrame(rows)
    res.to_csv(PROCESSED_DIR / "methods_backtest.csv", index=False)
    return res, barry, zone
