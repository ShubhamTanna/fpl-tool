"""Chip windows: which chip copies are still to play. The strategy (when to play each, and the
teams) is in chip_strategy.py.

Older notes, kept for the record. The first chip planner measured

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


def available(chip_windows: list[dict], used: dict[int, str], next_gw: int) -> pd.DataFrame:
    """One row per chip copy not yet played whose window has not closed:
    name, start_gw, stop_gw. `used` is {gameweek: chip name} from the team's history."""
    rows = []
    for w in chip_windows:
        spent = any(name == w["name"] and w["start_event"] <= gw <= w["stop_event"] for gw, name in used.items())
        if not spent and w["stop_event"] >= next_gw:
            rows.append({"chip": w["name"], "start_gw": max(w["start_event"], next_gw), "stop_gw": w["stop_event"]})
    return pd.DataFrame(rows, columns=["chip", "start_gw", "stop_gw"])


NAMES = {"wildcard": "Wildcard", "freehit": "Free Hit", "bboost": "Bench Boost", "3xc": "Triple Captain"}
