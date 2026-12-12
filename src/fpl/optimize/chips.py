"""Chip planner: what each chip still available would add in each gameweek of the projection.

Every value is measured against the same baseline: the current squad kept as it is, with its
best XI and captain each week (the transfer planner's "no transfers" plan). That keeps the
numbers comparable across chips and weeks, but it is not the same as the plan you will
actually follow: transfers you make anyway shrink the value of a Wildcard.

  Triple Captain  the captain's xP once more (he scores 3x instead of 2x)
  Bench Boost     the four bench players' xP, all counted
  Free Hit        best squad for that one week within the squad's selling value, minus the
                  baseline XI for that week
  Wildcard        best squad for the weeks from that one to the end of the horizon, minus the
                  baseline over the same weeks (later weeks weighted down as in the planner).
                  Weeks past the horizon are not counted, so a late Wildcard looks worse than it is.

Which chips exist and when they expire come from FPL's own settings (bootstrap-static "chips").
"""
import pandas as pd

from .models import DECAY, build_squad, pick_team
from .rules import Rules


def available(chip_windows: list[dict], used: dict[int, str], next_gw: int) -> pd.DataFrame:
    """One row per chip copy not yet played whose window has not closed:
    name, start_gw, stop_gw. `used` is {gameweek: chip name} from the team's history."""
    rows = []
    for w in chip_windows:
        spent = any(name == w["name"] and w["start_event"] <= gw <= w["stop_event"] for gw, name in used.items())
        if not spent and w["stop_event"] >= next_gw:
            rows.append({"chip": w["name"], "start_gw": max(w["start_event"], next_gw), "stop_gw": w["stop_event"]})
    return pd.DataFrame(rows, columns=["chip", "start_gw", "stop_gw"])


def _xi_value(pick: dict) -> float:
    """Points the baseline expects that week: XI with the captain doubled."""
    return pick["xp"]


def chip_values(team: dict, proj: pd.DataFrame, players: pd.DataFrame, rules: Rules,
                gws: list[int], chips: list[str]) -> pd.DataFrame:
    """Extra xP of each chip in each gameweek of `gws`, over the no-transfer baseline."""
    p = players.set_index("player_id")
    budget = int(sum(team["sell_price"].get(i, p.now_cost[i]) for i in team["squad"]) + team["bank"])
    xp = proj.pivot_table(index="player_id", columns="gw", values="xp", aggfunc="sum")
    base = {gw: pick_team(team["squad"], proj, players, rules, gw) for gw in gws}
    rows = []
    for k, gw in enumerate(gws):
        b = base[gw]
        x = xp[gw].reindex(team["squad"]).fillna(0.0)
        row = {"gw": gw, "baseline": float(b["xp"])}
        if "3xc" in chips:
            row["3xc"] = float(x[b["captain"]])
            row["3xc_who"] = int(b["captain"])
        if "bboost" in chips:
            row["bboost"] = float(x[b["bench"]].sum())
        if "freehit" in chips:
            fh = build_squad(proj, players, rules, [gw], budget=budget)
            row["freehit"] = float(fh["gws"][0]["xp"] - b["xp"])
        if "wildcard" in chips:
            rest = gws[k:]
            wc = build_squad(proj, players, rules, rest, budget=budget)
            row["wildcard"] = float(sum(DECAY ** j * (g["xp"] - base[g["gw"]]["xp"]) for j, g in enumerate(wc["gws"])))
            row["wildcard_weeks"] = len(rest)
        rows.append(row)
    return pd.DataFrame(rows)


NAMES = {"wildcard": "Wildcard", "freehit": "Free Hit", "bboost": "Bench Boost", "3xc": "Triple Captain"}


def chip_table(values: pd.DataFrame, avail: pd.DataFrame) -> pd.DataFrame:
    """One row per chip copy still to play: its xP gain in each projected week inside its window
    (blank outside it), the best such week, and whether the window closes inside the projection
    (then the chip must be played by its last week or it is lost)."""
    last = int(values.gw.max())
    rows = []
    for _, a in avail.iterrows():
        v = values.set_index("gw")[a.chip]
        inside = v[(v.index >= a.start_gw) & (v.index <= a.stop_gw)]
        row = {"Chip": NAMES[a.chip], "Window": f"GW{a.start_gw}-{a.stop_gw}"}
        for gw in values.gw:
            row[f"GW{gw}"] = float(inside.get(gw, float("nan")))
        if len(inside):
            row["Best week"] = f"GW{int(inside.idxmax())}"
            row["Best gain"] = float(inside.max())
        row["Expires in view"] = a.stop_gw <= last
        rows.append(row)
    return pd.DataFrame(rows)


def chip_plan(team: dict, proj: pd.DataFrame, players: pd.DataFrame, rules: Rules,
              gws: list[int], chip: str, gw: int) -> dict:
    """What playing `chip` in gameweek `gw` looks like, against keeping the current squad.

    Returns the squad and the picks for each week it affects, the expected score with and
    without the chip (XI with the captain doubled; plain totals, no weighting of later weeks),
    and for Free Hit and Wildcard the players out and in.
      3xc       the captain from the current squad scores 3x: score + his xP once more
      bboost    the current squad's best XI plus all four bench players
      freehit   the best squad for that one week within selling value + bank; reverts after
      wildcard  the best squad for that week to the end of the view; it is kept afterwards
    """
    p = players.set_index("player_id")
    budget = int(sum(team["sell_price"].get(i, p.now_cost[i]) for i in team["squad"]) + team["bank"])
    xp = proj[proj.gw.isin(gws)].pivot_table(index="player_id", columns="gw", values="xp", aggfunc="sum")
    weeks = [g for g in gws if g >= gw] if chip == "wildcard" else [gw]
    base = {g: pick_team(team["squad"], proj, players, rules, g) for g in weeks}
    without = float(sum(b["xp"] for b in base.values()))
    out = {"chip": chip, "gw": gw, "weeks": weeks, "budget": budget, "without": without, "squad": team["squad"],
           "without_by_week": {g: float(b["xp"]) for g, b in base.items()},
           "picks": base, "ins": [], "outs": []}
    if chip in ("3xc", "bboost"):
        b, x = base[gw], xp[gw].reindex(team["squad"]).fillna(0.0)
        if chip == "3xc":
            out["with"] = without + float(x[b["captain"]])
            out["captain_options"] = [(int(i), float(x[i])) for i in x[b["xi"]].sort_values(ascending=False).index[:3]]
        else:
            out["with"] = without + float(x[b["bench"]].sum())
    else:
        best = build_squad(proj, players, rules, weeks, budget=budget)
        out["squad"], out["cost"] = best["squad"], best["cost"]
        out["picks"] = {g["gw"]: g for g in best["gws"]}
        out["with"] = float(sum(g["xp"] for g in best["gws"]))
        out["outs"] = [i for i in team["squad"] if i not in best["squad"]]
        out["ins"] = [i for i in best["squad"] if i not in team["squad"]]
    out["gain"] = out["with"] - without
    return out
