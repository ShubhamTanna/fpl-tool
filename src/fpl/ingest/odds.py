"""Bookmaker odds from football-data.co.uk, turned into expected goals per team per match.

Source: football-data.co.uk (free, no key). One CSV per season with every finished Premier
League match, and fixtures.csv with the coming round. Columns used: the market average
pre-match odds for home / draw / away (AvgH, AvgD, AvgA) and over / under 2.5 goals
(Avg>2.5, Avg<2.5). Pre-match, not closing, odds are used everywhere, because only those
exist for matches not yet played.

From odds to expected goals: remove the bookmaker margin (scale each market's implied
probabilities to sum to 1), then find the home and away expected goals (lam_h, lam_a) whose
independent Poisson scores give the closest home-win, away-win and over-2.5 probabilities.
Clubs are matched to FPL ids by kick-off date, not by name.
"""
import io
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

from . import cache

BASE = "https://www.football-data.co.uk"
SEASON_CODE = {"2023-24": "2324", "2024-25": "2425", "2025-26": "2526", "2026-27": "2627"}
COLS = ["Date", "HomeTeam", "AwayTeam", "AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5"]


def _csv(name: str, path: str, max_age_hours: float | None) -> pd.DataFrame:
    """Download a CSV through the shared cache (as text in data/raw/odds/...)."""
    hit = cache._latest(f"odds/{name}")
    now = datetime.now(timezone.utc)
    if hit and (max_age_hours is None or (now - hit[1]).total_seconds() < max_age_hours * 3600):
        text = hit[0].read_text()
    else:
        resp = requests.get(BASE + path, headers=cache.HEADERS, timeout=30)
        resp.raise_for_status()
        text = resp.content.decode("utf-8-sig", errors="replace")
        out = cache.RAW_DIR / f"odds/{name}_{now.strftime(cache.STAMP_FMT)}.json"   # .json name keeps cache._latest working
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
        if hit:
            hit[0].unlink()
    df = pd.read_csv(io.StringIO(text))
    return df


def season_odds(season: str, max_age_hours: float | None = 24.0) -> pd.DataFrame:
    """Finished matches of a season with odds. A past season's file never changes."""
    live = season == max(SEASON_CODE)
    df = _csv(f"E0_{season}", f"/mmz4281/{SEASON_CODE[season]}/E0.csv", max_age_hours if live else None)
    return df[COLS].dropna(subset=["HomeTeam"])


def upcoming_odds(max_age_hours: float = 6.0) -> pd.DataFrame:
    """The coming Premier League round, with odds (usually one gameweek)."""
    df = _csv("fixtures", "/fixtures.csv", max_age_hours)
    return df[df.Div == "E0"][COLS]


# ---------- odds -> expected goals

_GRID = np.round(np.arange(0.06, 4.51, 0.02), 2)


def _grid_probs():
    k = np.arange(0, 11)
    fact = np.cumprod(np.r_[1, np.arange(1, 11)]).astype(float)
    pmf = np.exp(-_GRID[:, None]) * _GRID[:, None] ** k / fact          # lam x goals
    joint = pmf[:, None, :, None] * pmf[None, :, None, :]               # lam_h x lam_a x h x a
    h, a = np.meshgrid(k, k, indexing="ij")
    p_home = (joint * (h > a)).sum(axis=(2, 3))
    p_away = (joint * (h < a)).sum(axis=(2, 3))
    p_over = (joint * (h + a > 2)).sum(axis=(2, 3))
    return p_home, p_away, p_over


_PROBS = None


def implied_goals(odds: pd.DataFrame) -> pd.DataFrame:
    """Add lam_h, lam_a (expected goals) and the margin-free probabilities to rows of odds."""
    global _PROBS
    if _PROBS is None:
        _PROBS = _grid_probs()
    ph, pa, po = _PROBS
    o = odds.dropna(subset=["AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5"]).copy()
    r = 1 / o[["AvgH", "AvgD", "AvgA"]].to_numpy()
    r = r / r.sum(axis=1, keepdims=True)
    ou = 1 / o[["Avg>2.5", "Avg<2.5"]].to_numpy()
    ou = ou / ou.sum(axis=1, keepdims=True)
    o["p_home"], o["p_draw"], o["p_away"], o["p_over"] = r[:, 0], r[:, 1], r[:, 2], ou[:, 0]
    lh, la = [], []
    for h_, a_, ov in zip(o.p_home, o.p_away, o.p_over):
        err = (ph - h_) ** 2 + (pa - a_) ** 2 + (po - ov) ** 2
        i, j = np.unravel_index(np.argmin(err), err.shape)
        lh.append(_GRID[i])
        la.append(_GRID[j])
    o["lam_h"], o["lam_a"] = lh, la
    return o


def match_fixtures(odds: pd.DataFrame, fixtures: pd.DataFrame) -> pd.DataFrame:
    """Attach FPL fixture_id to odds rows. fixtures: fixture_id, team_h, team_a, kickoff_time.

    A club name takes the FPL team id it shares most kick-off dates with (home side), so no
    name table is needed; then each row is matched on (team_h, team_a)."""
    f = fixtures.dropna(subset=["kickoff_time"]).copy()
    f["date"] = pd.to_datetime(f.kickoff_time, utc=True).dt.date
    o = odds.copy()
    o["date"] = pd.to_datetime(o.Date, dayfirst=True).dt.date
    votes = pd.concat([o.merge(f, on="date")[["HomeTeam", "team_h"]].set_axis(["name", "id"], axis=1),
                       o.merge(f, on="date")[["AwayTeam", "team_a"]].set_axis(["name", "id"], axis=1)])
    counts = votes.value_counts().reset_index()
    # a name's true id appears on every one of its dates; take the most frequent, one name per id
    names = counts.sort_values("count", ascending=False).drop_duplicates("name").drop_duplicates("id")
    tmap = names.set_index("name").id
    o["team_h"], o["team_a"] = o.HomeTeam.map(tmap), o.AwayTeam.map(tmap)
    return o.merge(f[["fixture_id", "team_h", "team_a"]], on=["team_h", "team_a"], how="left")


LIVE_OUT = cache.PROCESSED_DIR / "odds.parquet"


def build_live(fixtures: pd.DataFrame) -> pd.DataFrame:
    """Odds and implied expected goals for coming fixtures, written to odds.parquet.

    Club names are matched with this season's finished matches as well, so the kick-off-date
    vote has enough dates. Only fixtures not yet started are kept."""
    season = max(SEASON_CODE)
    played = season_odds(season).assign(upcoming=False)
    coming = upcoming_odds().assign(upcoming=True)
    o = match_fixtures(implied_goals(pd.concat([played, coming], ignore_index=True)), fixtures)
    todo = set(fixtures.loc[~fixtures.started.fillna(False).astype(bool), "fixture_id"])
    out = o[o.upcoming & o.fixture_id.isin(todo)].astype({"fixture_id": int})
    out = out[["fixture_id", "HomeTeam", "AwayTeam", "p_home", "p_draw", "p_away", "p_over", "lam_h", "lam_a"]]
    out.to_parquet(LIVE_OUT, index=False)
    return out
