"""Shared loaders and display helpers for every page."""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from fpl.optimize.checker import check_lineup, check_squad  # noqa: E402
from fpl.optimize.models import build_squad  # noqa: E402
from fpl.optimize.rules import load_rules  # noqa: E402

P = ROOT / "data" / "processed"
PARTS = {"xp_app": "Appearance", "xp_goals": "Goals", "xp_assists": "Assists", "xp_cs": "Clean sheet",
         "xp_conceded": "Conceded", "xp_saves": "Saves", "xp_dc": "Def. contribution",
         "xp_bonus": "Bonus", "xp_cards": "Cards"}
POSITIONS = ["GKP", "DEF", "MID", "FWD"]

# Numbers in monospace wherever CSS can reach them (metrics, labels); the rest of the look
# is set in .streamlit/config.toml and the Plotly template in viz.py.
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,700;0,900;1,700&family=Newsreader:opsz,wght@6..72,400;6..72,500&display=swap');
.stApp { font-variant-numeric: tabular-nums; }
/* portfolio grammar (shubhamtanna.in): serif statements, hairline section rules with a red square,
   Newsreader for reading, mono for labels. Body text and tables stay Roboto (equal-width digits). */
h1 { letter-spacing: -.01em; font-variant-numeric: lining-nums; }
h3 { border-top: 1.5px solid #EBEAE5; padding-top: 16px !important; margin-top: 40px !important;
     font-variant-numeric: lining-nums; }
h3::before { content: ""; display: inline-block; width: 8px; height: 8px; background: #ff0000;
     margin-right: 12px; vertical-align: middle; position: relative; top: -4px; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
  font-family: "Newsreader", Georgia, serif !important; font-size: 15.5px; line-height: 1.5; color: #9D9B95; }
[data-testid="stMetricValue"] { font-family: "Playfair Display", Georgia, serif; font-weight: 900;
  font-variant-numeric: lining-nums; }
[data-testid="stWidgetLabel"] p, [data-testid="stMetricLabel"] p {
  font: 500 11px "JetBrains Mono", ui-monospace, Menlo, monospace;
  text-transform: uppercase; letter-spacing: .08em; color: #9D9B95; }
button[kind="primary"], button[kind="primary"] p { color: #151515; font-weight: 700; }
button, a { transition: transform .15s; }
button:hover { transform: translateY(-1px); }
</style>"""


def apply_theme() -> None:
    st.html(CSS)


@st.cache_data(show_spinner=False)
def _table(name: str, mtime: float) -> pd.DataFrame:
    return pd.read_parquet(P / f"{name}.parquet")


def table(name: str) -> pd.DataFrame:
    """A processed table. Re-read automatically when the file on disk changes."""
    return _table(name, (P / f"{name}.parquet").stat().st_mtime)


@st.cache_resource
def rules():
    return load_rules()


# ---------------------------------------------------------------- mode, user store
import hashlib  # noqa: E402
import json  # noqa: E402

from fpl import config  # noqa: E402
from fpl.user.store import FileStore, SessionStore  # noqa: E402


def app_mode() -> str:
    """"public" on the hosted app (set APP_MODE in its secrets), else "local"."""
    try:
        secret = st.secrets.get("APP_MODE")
    except Exception:  # no secrets file: running locally
        secret = None
    return config.app_mode(secret)


def is_public() -> bool:
    return app_mode() == "public"


def user_store():
    """Drafts and boosts: a file in data/user/ locally, the visitor's own session on the hosted app."""
    return SessionStore(st.session_state) if is_public() else FileStore()


def boosts_log() -> list[dict]:
    return user_store().load("boosts", [])


def _boosts_json() -> str:
    from fpl.user import boosts as bo
    return json.dumps(bo.for_model(boosts_log()), sort_keys=True)


def proj() -> pd.DataFrame:
    """The projections every page uses: built live from the data tables, with this user's boosts."""
    return _proj(_files_stamp(), _boosts_json())


@st.cache_data(show_spinner=False, max_entries=64)
def _proj(stamp: str, boosts_json: str) -> pd.DataFrame:
    from fpl.model.xp import project
    # every table the pipeline uses, odds included, so the app projects exactly what the scripts and the
    # backtest do (a hand-written list here once left the odds out)
    out, _ = project({n: table(n) for n in pipeline.TABLES if (P / f"{n}.parquet").exists()},
                     boosts=json.loads(boosts_json))
    return out


def gameweeks() -> list[int]:
    return sorted(int(g) for g in proj().gw.unique())


def xp_grid(gws: list[int]) -> pd.DataFrame:
    p = proj()
    return p[p.gw.isin(gws)].pivot(index="player_id", columns="gw", values="xp")


def player_rows(ids: list[int], gws: list[int], extra: dict | None = None) -> pd.DataFrame:
    """Display table for a list of players: name, position, club, price and xP per gameweek."""
    p, xp = table("players").set_index("player_id"), xp_grid(gws)
    df = pd.DataFrame({"Player": p.web_name[ids].values, "Pos": p.position[ids].values,
                       "Club": p.team[ids].values, "Price": (p.now_cost[ids] / 10).values})
    for k, v in (extra or {}).items():
        df[k] = v
    for g in gws:
        df[f"GW{g}"] = xp.loc[ids, g].round(2).values
    return df


def show(df: pd.DataFrame, decimals: int = 2, heat: list[str] | None = None, **kw):
    """A table in the shared style (see viz.style). decimals: 1 for summaries, 2 for breakdowns."""
    import viz
    s, cfg = viz.style(df, decimals, heat)
    return st.dataframe(s, hide_index=True, width="stretch", column_config=cfg, **kw)


@st.cache_data(show_spinner=False, max_entries=32)
def run_squad(horizon: int, budget: int, stamp: str):
    r, players = rules(), table("players")
    gws = gameweeks()[:horizon]
    res = build_squad(proj(), players, r, gws, budget=budget)
    errs = check_squad(res["squad"], players, r)
    for g in res["gws"]:
        errs += check_lineup(g["xi"], g["bench"], g["captain"], g["vice"], g["squad"], players, r)
    return res, errs


# ---------------------------------------------------------------- team, names, tables
from fpl.ingest.team import load_team  # noqa: E402

IST = "Asia/Kolkata"


def next_gw() -> int:
    return gameweeks()[0]


def deadline_text() -> str:
    ev = table("events")
    d = ev.loc[ev.gw == next_gw(), "deadline_time"].iloc[0].tz_convert(IST)
    return f"GW{next_gw()} deadline: {d:%a %d %b, %H:%M} IST"


def _files_stamp() -> str:
    """Changes whenever the data on disk changes."""
    return str(max((P / f"{n}.parquet").stat().st_mtime for n in ("players", "projections", "player_gw")))


def data_stamp() -> str:
    """Cache key for anything built from the projections: the data on disk plus this user's boosts.
    Including the boosts keeps one visitor's boosts out of another visitor's cached results."""
    return _files_stamp() + "|" + hashlib.sha1(_boosts_json().encode()).hexdigest()[:12]


def data_updated_text() -> str:
    from fpl.pipeline import read_meta
    meta = read_meta()
    if not meta.get("built_at"):
        return "Data build time unknown."
    when = pd.Timestamp(meta["built_at"]).tz_convert(IST)
    out = f"Data updated {when:%a %d %b %Y, %H:%M} IST (after GW{meta.get('data_gw', '?')})"
    if meta.get("template_gw"):
        out += f"; top-1,000 ownership from GW{meta['template_gw']}"
    return out + "."


# ---------------------------------------------------------------- team ID
TEAM_KEY = "team"      # widget key and the ?team= query parameter


class TeamError(Exception):
    """A team ID was entered but the team could not be loaded. The message is shown as is."""


def current_team_id() -> int | None:
    team, err = config.parse_team_id(st.session_state.get(TEAM_KEY))
    return None if err else team


@st.cache_data(show_spinner="Loading team from FPL...", ttl=1800, max_entries=200)
def _load_team(tid: int, files_stamp: str) -> dict:
    r = rules()
    return load_team(tid, table("players"), table("player_gw"), next_gw() - 1, r.sell_fee, r.max_free_transfers)


def my_team(stamp: str | None = None) -> dict:
    """The entered team for the next gameweek, with transfers already made applied.
    Cached per team ID (FPL team data is public). Raises TeamError if there is no usable ID."""
    from fpl.ingest.team import describe_fpl_error
    tid = current_team_id()
    if tid is None:
        raise TeamError("No team ID entered.")
    try:
        return _load_team(tid, _files_stamp())
    except Exception as e:  # network, 404 for a wrong ID, FPL updating
        raise TeamError(describe_fpl_error(e, tid, next_gw() - 1)) from None


def team_or_none() -> dict | None:
    """The team, or None if no ID is entered or it cannot be loaded (the header shows why)."""
    try:
        return my_team()
    except TeamError:
        return None


def require_team() -> dict:
    """For pages that need a team: the team, or a prompt and stop."""
    if current_team_id() is None:
        st.info("Enter your FPL team ID in the box at the top of the page. It is the number after /entry/ in "
                "the address of your Points page on the FPL site.", title="This page needs a team ID")
        st.stop()
    try:
        return my_team()
    except TeamError as e:
        st.error(str(e), title="Could not load the team")
        st.stop()


def team_box() -> None:
    """The team ID box at the top of every page. Its value is shared by all pages through
    st.session_state and kept in the address as ?team=<id>, so a view can be bookmarked."""
    if TEAM_KEY not in st.session_state and not is_public():
        default = config.default_team_id()     # local only: FPL_TEAM_ID in .env pre-fills the box
        if default:
            st.session_state[TEAM_KEY] = str(default)
    row = st.container(horizontal=True, vertical_alignment="center", gap="medium")
    row.text_input("FPL team ID", key=TEAM_KEY, bind="query-params", placeholder="e.g. 1234567", max_chars=8,
                   width=200, label_visibility="collapsed",
                   help="Your FPL team ID: the number after /entry/ in the address of your Points page.")
    tid, err = config.parse_team_id(st.session_state.get(TEAM_KEY))
    if err:
        row.markdown(f":red[{err}]")
    elif tid is None:
        row.markdown(":gray[Enter an FPL team ID for My team and Drafts. Other pages work without one.]")
    else:
        try:
            row.markdown(f"**{my_team()['name']}** :gray[team {tid}]")
        except TeamError as e:
            row.markdown(f":red[{e}]")
    row.caption(data_updated_text())


BOOST_MARK = " [boost]"


def live_boosts() -> list[dict]:
    from fpl.user import boosts as bo
    return bo.live(boosts_log(), next_gw())


def names() -> pd.Series:
    """player_id -> display name. A player with a boost still in force is marked."""
    out = table("players").set_index("player_id").web_name.copy()
    for i in {b["player_id"] for b in live_boosts()}:
        if i in out.index:
            out[i] = out[i] + BOOST_MARK
    return out


@st.cache_data(show_spinner=False)
def base_proj(stamp: float) -> pd.DataFrame:
    """Projections with no boosts applied, for showing what a boost changes."""
    out, _ = project(tables())
    return out


def labels() -> dict[int, str]:
    """player_id -> 'Name (CLUB, POS, 5.5m)' for pickers."""
    p = table("players")
    return {i: f"{n} ({t}, {pos}, {c / 10:.1f}m)"
            for i, n, t, pos, c in zip(p.player_id, names().reindex(p.player_id), p.team, p.position, p.now_cost)}


def top1k() -> pd.Series:
    """player_id -> % of the scanned top managers who own him (0 if nobody does)."""
    return table("template").set_index("player_id").owned_pct


def top1k_caption() -> str:
    return (f"Top 1k % = share of the top {table('top_picks').entry.nunique():,} overall managers who owned "
            "the player when the template was last scanned (scripts/build_template.py).")


def breakdown(ids: list[int], gws: list[int], extra: dict | None = None) -> pd.DataFrame:
    """One row per player: fixtures, expected minutes, xP and every part of it, summed over `gws`."""
    d = proj()
    d = d[d.gw.isin(gws) & d.player_id.isin(ids)]
    agg = d.groupby("player_id").agg(opp=("opp", ", ".join), xmins=("xmins", "sum"), xp=("xp", "sum"),
                                     **{c: (c, "sum") for c in PARTS}).reindex(ids)
    p, own = table("players").set_index("player_id"), top1k()
    out = pd.DataFrame({"Player": names().reindex(ids).values, "Pos": p.position[ids].values,
                        "Club": p.team[ids].values, "Price": (p.now_cost[ids] / 10).values})
    for k, v in (extra or {}).items():
        out[k] = v
    out["Fixtures"] = agg.opp.values
    out["Top 1k %"] = own.reindex(ids).fillna(0).round(1).values
    out["xMins"] = agg.xmins.round(0).values
    out["xP"] = agg.xp.round(2).values
    for c, label in PARTS.items():
        out[label] = agg[c].round(2).values
    return out


def cards(res: dict, gw: int, projection: pd.DataFrame | None = None) -> pd.DataFrame:
    """Rows for viz.pitch from a lineup dict (xi, bench, captain, vice) for gameweek `gw`."""
    d = proj() if projection is None else projection
    d = d[d.gw == gw].set_index("player_id")
    p = table("players").set_index("player_id")
    rows = []
    for k, i in enumerate(res["xi"] + res["bench"]):
        chance, status = p.chance_of_playing_next_round[i], p.status[i]
        flag = f"{int(chance)}%" if pd.notna(chance) and chance < 100 else ("flag" if status != "a" else "")
        rows.append({"name": p.web_name[i], "team": p.team[i], "pos": p.position[i],
                     "opp": d.opp.get(i, "-"), "xp": float(d.xp.get(i, 0.0)),
                     "slot": "XI" if k < len(res["xi"]) else f"B{k - len(res['xi']) + 1}",
                     "role": "C" if i == res["captain"] else "V" if i == res["vice"] else "",
                     "boosted": bool(d.boosted.get(i, False)) if "boosted" in d else False, "flag": flag})
    return pd.DataFrame(rows)


PITCH_CAPTION = ("Card = club colour, opponent, xP. (C) captain with a bright border, (V) vice, [boost] = your "
                 "boost applies, amber border with a % = FPL injury flag and chance of playing.")


# ---------------------------------------------------------------- past gameweeks and auto-picks
from fpl import pipeline  # noqa: E402
from fpl.model.xp import project  # noqa: E402
from fpl.optimize.models import pick_team  # noqa: E402


def tables() -> dict:
    return {n: table(n) for n in pipeline.TABLES}


def finished_gws() -> list[int]:
    ev = table("events")
    return sorted(int(g) for g in ev.loc[ev.finished, "gw"])


@st.cache_data(show_spinner=False)
def past_proj(gw: int, stamp: float) -> pd.DataFrame:
    """xP for a finished gameweek as the model would have projected it beforehand: only matches
    before `gw` are used. Injury flags of the time are not available, so none are applied."""
    out, _ = project(tables(), as_of_gw=gw - 1, horizon=1, use_availability=False)
    return out


@st.cache_data(show_spinner=False)
def actual_points(stamp: float) -> pd.DataFrame:
    """Rows = players, columns = gameweeks, values = FPL points scored (0 if he had no match)."""
    return table("player_gw").pivot_table(index="player_id", columns="gw", values="total_points",
                                          aggfunc="sum", fill_value=0)


@st.cache_data(show_spinner=False)
def auto_pick(squad: tuple, gw: int, stamp: float) -> dict | None:
    """Best XI, bench order and captain for `squad` in `gw`, chosen by the optimizer's pick_team.

    For a finished gameweek the choice uses the projection made before it, and `actual` is what
    that XI scored with the captain doubled (no automatic substitutions, no chips)."""
    players, done = table("players"), gw in finished_gws()
    if not set(squad) <= set(players.player_id):
        return None                                   # a player has left the game
    res = pick_team(list(squad), past_proj(gw, stamp) if done else proj(), players, rules(), gw)
    res["actual"] = None
    if done:
        pts = actual_points(stamp)[gw].reindex(res["xi"]).fillna(0)
        res["actual"] = int(pts.sum() + pts[res["captain"]])
    return res


@st.cache_data(show_spinner=False, max_entries=2000)
def real_squad(tid: int, gw: int) -> tuple:
    """The 15 players a team held in a finished gameweek (from FPL; finished weeks never change)."""
    from fpl.ingest.team import picks_history
    return tuple(x["element"] for x in picks_history(tid, [gw])[gw]["picks"])


def real_like_for_like(gw: int, stamp: str) -> int | None:
    """The real team's score for a finished gameweek by the drafts' method: the squad it held,
    auto-picked XI from the projection made beforehand, captain doubled, no automatic
    substitutions, no chips, no hits."""
    try:
        squad = real_squad(current_team_id(), gw)
    except Exception:  # the team did not exist yet that gameweek, or FPL is unreachable
        return None
    res = auto_pick(squad, gw, stamp)
    return None if res is None else res["actual"]


def storage_note() -> None:
    """Say where drafts and boosts are kept."""
    if is_public():
        st.info("Nothing is stored on the server. Your drafts and boosts live in this browser tab only and are "
                "gone when you close it. Use Download to keep them and Upload to bring them back next time.",
                title="Your data stays with you")
    else:
        st.caption("Running locally: drafts and boosts are saved on this computer in data/user/ (never committed).")


def download_upload(name: str, validate, what: str) -> None:
    """Download and Upload buttons (JSON) for one store entry: 'drafts' or 'boosts'."""
    from fpl.user import store as us
    data = user_store().load(name, [])
    a, b = st.columns([1, 2], vertical_alignment="bottom")
    a.download_button(f"Download {what} (JSON)", us.to_json(data), f"fpl-{name}.json", "application/json",
                      disabled=not data, width="stretch")
    up = b.file_uploader(f"Upload {what} (JSON)", type=["json"], key=f"upload_{name}",
                         help=f"A file saved with Download {what}. It replaces the {what} you have now.")
    if up is not None and st.session_state.get(f"uploaded_{name}") != up.file_id:
        try:
            obj = us.from_json(up.getvalue())
        except ValueError as e:
            st.error(str(e))
            return
        errs = validate(obj)
        if errs:
            st.error(f"That file was not loaded: " + "; ".join(errs[:5]))
            return
        user_store().save(name, obj)
        st.session_state[f"uploaded_{name}"] = up.file_id     # load each file once, not on every rerun
        st.success(f"Loaded {len(obj)} {what} from {up.name}.")
        st.rerun()
