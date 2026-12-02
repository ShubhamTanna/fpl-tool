"""Team grade: how good is this squad for the next few gameweeks, before any transfer?

Measured on one quantity, "squad xP": the sum over the gameweeks of the best XI's xP from the
15 (valid formation, captain doubled), with no transfers. Then:

  % of best      squad xP as a share of the best squad the optimizer can build within the same
                 budget (selling value + bank) for the same gameweeks
  Rank           squad xP against the top 1,000 overall managers' squads (as last scanned,
                 Free Hit squads left out), scored the same way. Their budgets are not public,
                 so they are not adjusted for: a richer squad has an edge.
  Grade          from the rank: A top 10% of the top 1,000, B next 20%, C next 30%, D next 20%,
                 E the rest. These cut-offs are a judgement call.
  Gaps           by position, his XI's xP against the best squad's; and for each player, the best
                 same-position replacement affordable with his selling price plus the bank.
"""
import numpy as np
import pandas as pd

from ..optimize.models import build_squad
from ..optimize.rules import Rules

FORMATIONS = [(d, m, 10 - d - m) for d in range(3, 6) for m in range(2, 6) if 1 <= 10 - d - m <= 3]
BANDS = [(10, "A"), (30, "B"), (60, "C"), (80, "D"), (100, "E")]


def best_xi_xp(squad_xp: pd.DataFrame) -> float:
    """Best XI + captain for one gameweek from rows with position and xp (one squad)."""
    by = {p: g.xp.sort_values(ascending=False).to_numpy() for p, g in squad_xp.groupby("position")}
    best = 0.0
    for d, m, f in FORMATIONS:
        parts = [by.get("GKP", np.zeros(0))[:1], by.get("DEF", np.zeros(0))[:d],
                 by.get("MID", np.zeros(0))[:m], by.get("FWD", np.zeros(0))[:f]]
        xi = np.concatenate(parts)
        if len(xi) == 11:
            best = max(best, xi.sum() + xi.max())
    return best


def squad_xp(squad: list[int], proj: pd.DataFrame, gws: list[int]) -> float:
    rows = proj[proj.player_id.isin(squad) & proj.gw.isin(gws)]
    rows = rows.groupby(["gw", "player_id", "position"], as_index=False).xp.sum()
    return float(sum(best_xi_xp(g) for _, g in rows.groupby("gw")))


def top_scores(top_picks: pd.DataFrame, proj: pd.DataFrame, gws: list[int]) -> pd.Series:
    """Squad xP of each stored top-1,000 squad (Free Hit weeks left out)."""
    keep = top_picks[top_picks.chip.fillna("") != "freehit"]
    rows = (keep[["entry", "player_id"]].merge(proj[proj.gw.isin(gws)], on="player_id")
            .groupby(["entry", "gw", "player_id", "position"], as_index=False).xp.sum())
    per_gw = rows.groupby(["entry", "gw"])[["position", "xp"]].apply(best_xi_xp)
    return per_gw.groupby("entry").sum()


def letter(pct_beaten: float) -> str:
    """pct_beaten = share of top-1,000 squads with more squad xP (0 = best of them)."""
    return next(g for cut, g in BANDS if pct_beaten < cut)


def grade(team: dict, proj: pd.DataFrame, players: pd.DataFrame, rules: Rules, gws: list[int],
          top_picks: pd.DataFrame | None) -> dict:
    p = players.set_index("player_id")
    budget = int(sum(team["sell_price"].get(i, p.now_cost[i]) for i in team["squad"]) + team["bank"])
    mine = squad_xp(team["squad"], proj, gws)
    best = build_squad(proj, players, rules, gws, budget=budget)
    best_xp = float(sum(g["xp"] for g in best["gws"]))
    out = {"gws": gws, "budget": budget, "squad_xp": mine, "best_xp": best_xp, "pct_of_best": 100 * mine / best_xp,
           "best_squad": best["squad"]}
    if top_picks is not None and len(top_picks):
        top = top_scores(top_picks, proj, gws)
        beaten = 100 * float((top > mine).mean())
        out.update(top_n=len(top), top_median=float(top.median()), pct_beaten=beaten, grade=letter(beaten),
                   top_scores=top)
    out["by_position"] = _by_position(team["squad"], best["squad"], proj, gws)
    out["upgrades"] = _upgrades(team, proj, players, gws)
    return out


def _xi_rows(squad, proj, gws):
    """The XI each gameweek (best formation) as rows: gw, player_id, position, xp."""
    rows = proj[proj.player_id.isin(squad) & proj.gw.isin(gws)].groupby(
        ["gw", "player_id", "position"], as_index=False).xp.sum()
    picked = []
    for gw, g in rows.groupby("gw"):
        by = {pos: gg.sort_values("xp", ascending=False) for pos, gg in g.groupby("position")}
        best, best_v = None, -1.0
        for d, m, f in FORMATIONS:
            xi = pd.concat([by.get("GKP", g[:0]).head(1), by.get("DEF", g[:0]).head(d),
                            by.get("MID", g[:0]).head(m), by.get("FWD", g[:0]).head(f)])
            if len(xi) == 11 and xi.xp.sum() > best_v:
                best, best_v = xi, xi.xp.sum()
        picked.append(best)
    return pd.concat(picked)


def _by_position(mine, best, proj, gws) -> pd.DataFrame:
    a = _xi_rows(mine, proj, gws).groupby("position").xp.sum()
    b = _xi_rows(best, proj, gws).groupby("position").xp.sum()
    out = pd.DataFrame({"Yours": a, "Best squad": b}).reindex(["GKP", "DEF", "MID", "FWD"]).fillna(0.0)
    out["Gap"] = out["Yours"] - out["Best squad"]
    return out.rename_axis("Position").reset_index()


def _upgrades(team, proj, players, gws) -> pd.DataFrame:
    """For each squad player: the best same-position player he could be swapped for with his
    selling price plus the bank, keeping the 3-per-club rule, and the xP gained over the weeks."""
    p = players.set_index("player_id")
    tot = proj[proj.gw.isin(gws)].groupby("player_id").xp.sum()
    clubs = p.team[team["squad"]].value_counts()
    pool = p[(p.status != "u") & ~p.index.isin(team["squad"])].assign(xp=tot).dropna(subset=["xp"])
    rows = []
    for i in team["squad"]:
        cash = team["sell_price"].get(i, p.now_cost[i]) + team["bank"]
        ok = pool[(pool.position == p.position[i]) & (pool.now_cost <= cash)]
        ok = ok[ok.team.map(lambda t: clubs.get(t, 0) - (t == p.team[i]) < 3)]
        if ok.empty:
            continue
        j = ok.xp.idxmax()
        rows.append({"player_id": i, "Pos": p.position[i], "xP": float(tot.get(i, 0.0)), "Best swap": int(j),
                     "Swap xP": float(ok.xp[j]), "Gain": float(ok.xp[j] - tot.get(i, 0.0)),
                     "Swap price": p.now_cost[j] / 10})
    return pd.DataFrame(rows).sort_values("Gain", ascending=False)
