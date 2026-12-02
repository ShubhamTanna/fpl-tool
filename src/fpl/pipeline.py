"""Rebuild everything the app reads: data tables, projections, ticker, signals, history.

data/processed/data_built_at.json records when the data was last rebuilt and which gameweeks
it covers; the app shows it as "Data updated".
"""
import json
from datetime import datetime, timezone

import pandas as pd

from .ingest import fotmob, fpl_api, odds
from .ingest.build import build_all, build_fixtures
from .ingest.cache import PROCESSED_DIR
from .ingest.history import build_history
from .insights.signals import underperformers
from .insights.ticker import fixture_ticker
from .model.xp import project

TABLES = ["teams", "players", "fixtures", "events", "player_gw", "player_seasons", "odds"]
FOREVER = 24 * 365 * 10
TICKER_GWS = 6
META = PROCESSED_DIR / "data_built_at.json"


def read_meta() -> dict:
    return json.loads(META.read_text()) if META.exists() else {}


def write_meta(**fields) -> dict:
    """Update data_built_at.json: the given fields plus the current time as built_at (UTC)."""
    meta = {**read_meta(), **fields, "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    META.write_text(json.dumps(meta, indent=1, sort_keys=True))
    return meta


def last_finished_gw() -> int:
    ev = pd.read_parquet(PROCESSED_DIR / "events.parquet")
    return int(ev.loc[ev.finished, "gw"].max())


def load_tables() -> dict[str, pd.DataFrame]:
    return {n: pd.read_parquet(PROCESSED_DIR / f"{n}.parquet") for n in TABLES}


def new_matches_played() -> bool:
    """True if FPL shows finished fixtures that data/processed/player_gw does not have yet."""
    fx = build_fixtures(fpl_api.fixtures(0))
    done = set(fx.loc[fx.finished, "fixture_id"])
    have = set(pd.read_parquet(PROCESSED_DIR / "player_gw.parquet", columns=["fixture_id"]).fixture_id)
    return not done <= have


def rebuild_derived(tables: dict | None = None) -> dict:
    """Projections, fixture ticker, underperformer signal and the all-seasons history table."""
    t = tables or load_tables()
    proj, _ = project(t)
    proj.to_parquet(PROCESSED_DIR / "projections.parquet", index=False)
    gws = sorted(proj.gw.unique())[:TICKER_GWS]
    fixture_ticker(t["player_gw"], t["fixtures"], t["teams"], gws).to_parquet(PROCESSED_DIR / "ticker.parquet", index=False)
    underperformers(t["players"], t["player_gw"], flagged_only=False).to_parquet(
        PROCESSED_DIR / "signals.parquet", index=False)
    build_history()
    return {"players": len(t["players"]), "matches": int(t["player_gw"].fixture_id.nunique()),
            "next_gw": int(gws[0])}


def refresh(progress=None) -> dict:
    """Fetch fresh FPL data and rebuild everything.

    Prices, injury news and fixtures are always re-fetched (two requests). Player match
    histories (one request per player, about a second each) are re-fetched only when FPL shows
    matches that the stored data lacks; otherwise the cached copies are reused.
    The top-1,000 template is not refreshed here: run scripts/build_template.py (about 17 minutes).
    """
    full = new_matches_played()
    tables = build_all(max_age_hours=0, history_max_age_hours=0 if full else FOREVER, progress=progress)
    try:  # bookmaker odds for the coming gameweek; without them the projection uses team ratings only
        tables["odds"] = odds.build_live(tables["fixtures"])
    except Exception:  # noqa: BLE001
        tables["odds"] = pd.read_parquet(odds.LIVE_OUT) if odds.LIVE_OUT.exists() else pd.DataFrame()
    fpl_api.save_game_rules(fpl_api.bootstrap())
    info = {**rebuild_derived(tables), "full_history": full}
    try:  # shot maps are an extra: a FotMob failure must not stop the FPL refresh
        info["shots"] = fotmob.build()
    except Exception as exc:  # noqa: BLE001
        info["shots_error"] = f"{type(exc).__name__}: {exc}"
    write_meta(data_gw=last_finished_gw())
    return info


def rebuild_template(n: int = 1000, progress=None) -> int:
    """Re-scan the top `n` overall managers' squads for the last finished gameweek (one request
    per manager, about a second each). Returns the number of managers scanned."""
    from .insights.template import anonymise, fetch_picks, template_table, top_entries
    players, events = (pd.read_parquet(PROCESSED_DIR / f"{x}.parquet") for x in ("players", "events"))
    gw = int(events.loc[events.finished, "gw"].max())
    entries = top_entries(n, gw)
    rows = []
    for k in range(0, len(entries), 25):                       # in batches, so progress can be shown
        rows.append(fetch_picks(entries[k:k + 25], gw, log_every=10 ** 9))
        if progress:
            progress(min(k + 25, len(entries)), len(entries))
    picks = anonymise(pd.concat(rows, ignore_index=True))
    picks.to_parquet(PROCESSED_DIR / "top_picks.parquet", index=False)
    template_table(picks, players).to_parquet(PROCESSED_DIR / "template.parquet", index=False)
    write_meta(template_gw=gw)
    return picks.entry.nunique()
