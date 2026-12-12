"""Chip strategy: when to play each chip, measured against your free-transfer plan.

The counterfactual is the transfer planner's plan with your free transfers (and any hits it
judges worth it), not "keep the squad as it is": a chip only earns what you could not have got
with ordinary transfers. Rules come from the published consensus (researched 12 Dec 2026):
the official FPL Scout (premierleague.com, 7 Dec 2026), Fantasy Football Hub, Fantasy Football
Fix, FPL Copilot, FPL Oracle, OneFPL, and how solver tools (FPL Review) value chips.

  Wildcard     worth it when 4+ players genuinely need replacing (fixing that many with free
               transfers takes a month, with hits 12+ points), played the week a fixture run or
               a squad "cliff" starts, and followed by a Bench Boost a week or two later.
  Free Hit     the best squad for one week; for a blank or a one-week disruption. Not worth it
               if you can field 11 likely starters or it changes only 2-3 places.
  Bench Boost  only when all four bench players will start, ideally a double gameweek, and
               soon after a Wildcard.
  Triple Capt. your best premium in a double gameweek or a soft fixture; not a rotation risk.
  All chips    one per gameweek. Doubles and blanks are where chips earn most: hold a chip
               whose window stays open past the view unless its week has a double or blank.

Thresholds below are the sources' numbers, not fitted. None of this is backtested.
"""
from itertools import product

import pandas as pd

from .models import build_squad, pick_team, plan_transfers
from .rules import Rules

WC_MIN_REPLACE = 4      # "four or more players need replacing" (FPL Oracle, FPL Copilot says 5)
WC_WINDOW = 5           # a Wildcard is judged on the next five gameweeks ("the next five or six")
WC_MIN_GAIN = 8.0       # gain over the free-transfer plan worth a chip: two hits (8 points)
CLIFF_DROP = 0.05       # a squad "cliff": share of the best possible XI falls 5 points below its run so far
FH_MIN_CHANGES = 4      # a Free Hit that changes 3 or fewer places is a waste (OneFPL)
FH_BLANK_PLAYERS = 4    # 4+ of your players without a fixture = a blank worth a Free Hit
BB_MIN_START = 0.75     # every bench player should be likely to start
TC_MIN_START = 0.85     # a captain who may be rotated is a poor Triple Captain
BB_AFTER_WC = (1, 2)    # Bench Boost one or two weeks after a Wildcard
HYBRID_HOLD_FROM = 20   # mode "hybrid": hold rules only for chips whose window ends GW20 or later
NAMES = {"wildcard": "Wildcard", "freehit": "Free Hit", "bboost": "Bench Boost", "3xc": "Triple Captain"}


# ---------------------------------------------------------------- per-player helpers
def start_chance(proj: pd.DataFrame, gw: int) -> pd.Series:
    """Chance each player starts that week (0 if no fixture): p_start x FPL availability."""
    d = proj[proj.gw == gw]
    return (d.p_start_used * d.avail).groupby(d.player_id).max()


def fixtures(proj: pd.DataFrame, gw: int) -> pd.Series:
    d = proj[proj.gw == gw]
    return d.groupby("player_id").n_fixtures.max()


# ---------------------------------------------------------------- pure rule checks (testable)
def wildcard_checks(replace: int, free_transfers: int, gain: float, weeks: int, cliff: bool) -> tuple[bool, list, list]:
    """(trigger, reasons, warnings) for a Wildcard."""
    reasons, warns = [], []
    test = replace >= WC_MIN_REPLACE and replace > free_transfers
    if test:
        reasons.append(f"replaces {replace} players, more than your {free_transfers} free transfer(s) can")
    else:
        warns.append(f"replaces only {replace} player(s); free transfers can do most of that")
    if gain >= WC_MIN_GAIN:
        reasons.append(f"+{gain:.1f} over your free-transfer plan in {weeks} weeks")
    else:
        warns.append(f"only {gain:+.1f} over your free-transfer plan in {weeks} weeks")
    if cliff:
        reasons.append("your squad's share of the best possible XI drops from this week")
    if weeks < WC_WINDOW:
        warns.append(f"only {weeks} week(s) of projections left to judge it on")
    return test and gain >= WC_MIN_GAIN, reasons, warns


def freehit_checks(changes: int, blanks: int, likely_starters: int, gain: float) -> tuple[bool, list, list]:
    reasons, warns = [], []
    if blanks >= FH_BLANK_PLAYERS:
        reasons.append(f"{blanks} of your players have no fixture")
    if likely_starters < 11:
        reasons.append(f"you can field only {likely_starters} likely starters")
    if changes < FH_MIN_CHANGES:
        warns.append(f"changes only {changes} place(s)")
    if likely_starters >= 11 and blanks < FH_BLANK_PLAYERS:
        warns.append("you can already field 11 likely starters")
    reasons.append(f"+{gain:.1f} that week over your free-transfer plan")
    return (blanks >= FH_BLANK_PLAYERS or likely_starters < 11) and changes >= FH_MIN_CHANGES, reasons, warns


def benchboost_checks(bench_start: list[float], bench_doubles: int, after_wc: bool, gain: float) -> tuple[bool, list, list]:
    reasons, warns = [], []
    low = [s for s in bench_start if s < BB_MIN_START]
    if not low:
        reasons.append("all four bench players are likely to start")
    else:
        warns.append(f"{len(low)} bench player(s) under {BB_MIN_START:.0%} to start")
    if bench_doubles:
        reasons.append(f"{bench_doubles} bench player(s) have a double gameweek")
    if after_wc:
        reasons.append("straight after your Wildcard, while all 15 are fresh")
    reasons.append(f"+{gain:.1f} from the bench")
    return (bench_doubles >= 2 or after_wc) and not low, reasons, warns


def triplecaptain_checks(start: float, lead: float, double: bool, gain: float) -> tuple[bool, list, list]:
    reasons, warns = [], []
    if double:
        reasons.append("your captain has a double gameweek")
    if start < TC_MIN_START:
        warns.append(f"captain only {start:.0%} likely to start")
    if lead < 0.3:
        warns.append(f"captain leads the next option by only {lead:.2f} xP")
    reasons.append(f"+{gain:.1f} (his points counted once more)")
    return double and start >= TC_MIN_START, reasons, warns


def schedule(options: dict, forced: set, synergy=None) -> dict:
    """Pick at most one chip per gameweek to maximise the total gain.

    options: {copy: {gw: gain}} for the weeks a copy may be played (empty = hold).
    forced: copies that must be played in view (their window closes inside it).
    synergy(assign) -> extra gain for combinations (Wildcard then Bench Boost).
    Returns {copy: gw or None}.
    """
    copies = list(options)
    choices = [[None] + sorted(options[k]) if k not in forced or not options[k] else sorted(options[k]) for k in copies]
    best, best_v = {k: None for k in copies}, float("-inf")
    for combo in product(*choices):
        weeks = [g for g in combo if g is not None]
        if len(weeks) != len(set(weeks)):
            continue
        assign = dict(zip(copies, combo))
        v = sum(options[k][g] for k, g in assign.items() if g is not None)
        if synergy:
            v += synergy(assign)
        if v > best_v:
            best, best_v = assign, v
    return best


# ---------------------------------------------------------------- the evaluation
def evaluate(team: dict, proj: pd.DataFrame, players: pd.DataFrame, rules: Rules, gws: list[int],
             copies: pd.DataFrame, mode: str = "rules") -> dict:
    """Everything the Chips section shows. copies: rows chip, start_gw, stop_gw (chips still to play).

    mode "rules" holds a chip whose window stays open unless its rule fires. Mode "xp" allows every week
    in view, so a chip goes in its best projected week. Mode "hybrid" does "xp" for first-half chips
    (doubles and blanks rarely come before GW20) and "rules" for second-half ones."""
    p = players.set_index("player_id")
    budget = int(sum(team["sell_price"].get(i, p.now_cost[i]) for i in team["squad"]) + team["bank"])
    xpw = proj[proj.gw.isin(gws)].pivot_table(index="player_id", columns="gw", values="xp", aggfunc="sum").fillna(0.0)
    plan = {g["gw"]: g for g in plan_transfers(team, proj, players, rules, gws)["gws"]}
    hold = {g: pick_team(team["squad"], proj, players, rules, g) for g in gws}
    best = {g: build_squad(proj, players, rules, [g], budget=budget) for g in gws}
    best_xp = {g: best[g]["gws"][0]["xp"] for g in gws}
    share_plan = {g: plan[g]["xp_net"] / best_xp[g] for g in gws}
    share_hold = {g: hold[g]["xp"] / best_xp[g] for g in gws}

    def cliff_at(g):
        prev = [share_plan[h] for h in gws if h < g]
        return bool(prev) and share_plan[g] < sum(prev) / len(prev) - CLIFF_DROP

    weekly = {}
    for g in gws:
        b = plan[g]
        sc, fx = start_chance(proj, g), fixtures(proj, g)
        x = xpw[g]
        # Free Hit
        fh = best[g]["gws"][0]
        fh_gain = fh["xp"] - b["xp_net"]
        changes = len(set(best[g]["squad"]) - set(b["squad"]))
        blanks = int(sum(fx.get(i, 0) == 0 for i in b["squad"]))
        likely = int(sum(sc.get(i, 0) >= BB_MIN_START for i in b["squad"]))
        # Bench Boost (on the free-transfer plan's squad)
        bench = b["bench"]
        bb_gain = float(x.reindex(bench).fillna(0).sum())
        bench_start = [float(sc.get(i, 0)) for i in bench]
        bench_doubles = int(sum(fx.get(i, 0) >= 2 for i in bench))
        # Triple Captain
        xi_x = x.reindex(b["xi"]).fillna(0).sort_values(ascending=False)
        cap = b["captain"]
        tc_gain = float(x.get(cap, 0))
        lead = float(xi_x.iloc[0] - xi_x.iloc[1]) if len(xi_x) > 1 else 0.0
        # Wildcard from this week, judged on WC_WINDOW weeks
        win = [h for h in gws if h >= g][:WC_WINDOW]
        wc = build_squad(proj, players, rules, win, budget=budget)
        wc_gain = sum(w["xp"] for w in wc["gws"]) - sum(plan[h]["xp_net"] for h in win)
        entering = plan[gws[gws.index(g) - 1]]["squad"] if g != gws[0] else team["squad"]
        replace = len(set(entering) - set(wc["squad"]))
        weekly[g] = {
            "freehit": {"gain": fh_gain, "squad": best[g]["squad"], "pick": fh, "changes": changes, "blanks": blanks,
                        "likely": likely, "check": freehit_checks(changes, blanks, likely, fh_gain)},
            "bboost": {"gain": bb_gain, "squad": b["squad"], "pick": b, "bench_start": bench_start,
                       "check": benchboost_checks(bench_start, bench_doubles, False, bb_gain)},
            "3xc": {"gain": tc_gain, "squad": b["squad"], "pick": b, "start": float(sc.get(cap, 0)), "lead": lead,
                    "options": [(int(i), float(v)) for i, v in xi_x.head(3).items()],
                    "check": triplecaptain_checks(float(sc.get(cap, 0)), lead, fx.get(cap, 0) >= 2, tc_gain)},
            "wildcard": {"gain": wc_gain, "squad": wc["squad"], "pick": wc["gws"][0], "weeks": win,
                         "picks": {w["gw"]: w for w in wc["gws"]}, "replace": replace,
                         "outs": [i for i in entering if i not in wc["squad"]],
                         "ins": [i for i in wc["squad"] if i not in entering],
                         "free_transfers": b["free_transfers"], "cliff": cliff_at(g), "cost": wc["cost"],
                         "check": wildcard_checks(replace, b["free_transfers"], wc_gain, len(win), cliff_at(g))},
        }

    # Bench Boost on the Wildcard squad one or two weeks later
    def bb_on_wc(w, g):
        pk = weekly[w]["wildcard"]["picks"].get(g)
        return float(xpw[g].reindex(pk["bench"]).fillna(0).sum()) if pk else None

    # which weeks each copy may go in
    last = gws[-1]
    options, forced, keys = {}, set(), []
    for _, c in copies.iterrows():
        k = (c.chip, int(c.start_gw), int(c.stop_gw))
        keys.append(k)
        weeks = [g for g in gws if c.start_gw <= g <= c.stop_gw]
        no_hold = mode == "xp" or (mode == "hybrid" and c.stop_gw < HYBRID_HOLD_FROM)
        if c.stop_gw <= last or no_hold:            # lost if not played in view (or no hold rule): every week allowed
            if c.stop_gw <= last:
                forced.add(k)
            options[k] = {g: weekly[g][c.chip]["gain"] for g in weeks if c.stop_gw <= last or weekly[g][c.chip]["gain"] > 0}
        else:                                       # window stays open: only weeks where its rule fires
            options[k] = {g: weekly[g][c.chip]["gain"] for g in weeks if weekly[g][c.chip]["check"][0]}

    def synergy(assign):
        extra = 0.0
        wcs = [g for k, g in assign.items() if k[0] == "wildcard" and g is not None]
        for k, g in assign.items():
            if k[0] == "bboost" and g is not None:
                for w in wcs:
                    if g - w in BB_AFTER_WC:
                        v = bb_on_wc(w, g)
                        if v is not None:
                            extra += v - weekly[g]["bboost"]["gain"]
        return extra

    assign = schedule(options, forced, synergy)
    wc_week = next((g for k, g in assign.items() if k[0] == "wildcard" and g is not None), None)
    rows = []
    for k in keys:
        chip, lo, hi = k
        g = assign[k]
        row = {"copy": k, "chip": chip, "window": f"GW{lo}-{hi}", "play": g, "forced": k in forced}
        if g is None:
            inview = [h for h in gws if lo <= h <= hi]
            fired = [h for h in inview if weekly[h][chip]["check"][0]]
            top = max(inview, key=lambda h: weekly[h][chip]["gain"]) if inview else None
            if fired:
                why = "Hold: another chip uses its best week."
            elif chip == "wildcard" and top is not None:
                w = weekly[top]["wildcard"]
                why = (f"Hold: no week passes the Wildcard test ({WC_MIN_REPLACE}+ players to replace and "
                       f"+{WC_MIN_GAIN:.0f} over your free-transfer plan). Best in view is GW{top}: "
                       f"{w['replace']} to replace, {w['gain']:+.1f}. Your free transfers can keep up for now.")
            elif chip == "freehit":
                why = "Hold: no blank gameweek or one-week disruption in view (you can field 11 likely starters)."
            elif chip == "bboost":
                why = "Hold: no double gameweek in view and no Wildcard to follow."
            else:
                why = "Hold: your captain has no double gameweek in view."
            row["why"] = why + (f" Window open to GW{hi}." if hi > last else "")
            row["gain"], row["warnings"] = None, []
        else:
            w = weekly[g][chip]
            trigger, reasons, warns = w["check"]
            gain = w["gain"]
            if chip == "bboost" and wc_week is not None and g - wc_week in BB_AFTER_WC:
                gain = bb_on_wc(wc_week, g)
                reasons = ["on your Wildcard squad, while all 15 are fresh"] + [r for r in reasons if not r.startswith("+")]
                reasons.append(f"+{gain:.1f} from the bench")
            lead_in = "Must be played by GW%d or lost. " % hi if k in forced and not trigger else ""
            row["why"] = lead_in + "; ".join(reasons).capitalize() + "."
            row["gain"], row["warnings"] = gain, warns
        rows.append(row)
    return {"rows": rows, "weekly": weekly, "plan": plan, "hold": hold, "best_xp": best_xp,
            "share_plan": share_plan, "share_hold": share_hold, "budget": budget, "gws": gws}
