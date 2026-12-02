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
