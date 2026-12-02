"""FotMob shot maps for the Premier League.

Source: the data embedded in FotMob's public web pages (the `__NEXT_DATA__` block), not its
`/api/` paths, which robots.txt disallows and which need a signed header. FotMob has no
official API, so the page layout can change without notice; `parse_match` fails loudly if
the fields it needs are missing.

Only the parts used here are cached (data/raw/fotmob/...), not the 1 MB pages. A finished
match never changes, so its cached copy is never re-fetched. Requests are spaced 1 second
apart through the shared cache module.
"""
import json
import re
import time
import unicodedata
from datetime import datetime, timezone

import pandas as pd
import requests

from . import cache

BASE = "https://www.fotmob.com"
LEAGUE_ID = 47  # Premier League on FotMob
NEXT_DATA = re.compile(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)

# FotMob pitch: x 0-105 along the pitch toward the goal attacked, y 0-68 across it.
PITCH_W = 68.0


def _page_data(url: str) -> dict:
    wait = cache.MIN_INTERVAL - (time.monotonic() - cache._last_request)
    if wait > 0:
        time.sleep(wait)
    resp = requests.get(url, headers=cache.HEADERS, timeout=30)
    cache._last_request = time.monotonic()
    resp.raise_for_status()
    m = NEXT_DATA.search(resp.text)
    if not m:
        raise RuntimeError(f"FotMob page layout changed: no __NEXT_DATA__ at {url}")
    return json.loads(m.group(1))["props"]["pageProps"]


def _cached(name: str, max_age_hours: float | None, build):
    """Cache `build()` as data/raw/<name>_<stamp>.json. max_age_hours None = never expires."""
    hit = cache._latest(name)
    now = datetime.now(timezone.utc)
    if hit and (max_age_hours is None or (now - hit[1]).total_seconds() < max_age_hours * 3600):
        return json.loads(hit[0].read_text())
    data = build()
    path = cache.RAW_DIR / f"{name}_{now.strftime(cache.STAMP_FMT)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    if hit:
        hit[0].unlink()
    return data


def season_matches(max_age_hours: float = 6.0, season: str | None = None) -> list[dict]:
    """Every league match of a season ("2024-2025"; None = current): id, page url, round,
    teams, finished. FotMob lists seasons back to 2021-2022. A past season never changes."""
    def build():
        q = f"?season={season}" if season else ""
        pp = _page_data(f"{BASE}/leagues/{LEAGUE_ID}/matches/premier-league{q}")
        out = []
        for m in pp["fixtures"]["allMatches"]:
            out.append({"match_id": int(m["id"]), "url": m["pageUrl"].split("#")[0],
                        "round": int(m["round"]) if str(m.get("round", "")).isdigit() else None,
                        "home": m["home"]["name"], "home_id": int(m["home"]["id"]),
                        "away": m["away"]["name"], "away_id": int(m["away"]["id"]),
                        "finished": bool(m["status"].get("finished")),
                        "kickoff": m["status"].get("utcTime")})
        return out
    name = f"fotmob/season_matches_{season}" if season else "fotmob/season_matches"
    return _cached(name, None if season else max_age_hours, build)


def parse_match(pp: dict) -> dict:
    """Keep the shot map and the line-ups (for name matching) from a match page."""
    c, g = pp["content"], pp["general"]
    shots = c["shotmap"]["shots"]
    keep = ["id", "teamId", "playerId", "playerName", "x", "y", "min", "eventType",
            "expectedGoals", "expectedGoalsOnTarget", "shotType", "situation", "period",
            "isOwnGoal", "isOnTarget", "isBlocked", "isFromInsideBox"]
    players = []
    for side in ("homeTeam", "awayTeam"):
        t = c["lineup"][side]
        for role in ("starters", "subs"):
            for p in t.get(role, []):
                players.append({"player_id": p["id"], "name": p["name"],
                                "first": p.get("firstName"), "last": p.get("lastName"),
                                "team_id": t["id"], "starter": role == "starters"})
    return {"match_id": int(g["matchId"]), "round": int(g["matchRound"]) if str(g.get("matchRound")).isdigit() else None,
            "home_id": g["homeTeam"]["id"], "away_id": g["awayTeam"]["id"],
            "shots": [{k: s.get(k) for k in keep} for s in shots], "players": players}


def match(m: dict) -> dict:
    """Parsed data for one finished match (cached forever)."""
    def build():
        # /match/<id> opens that exact match. The slug address in the fixture list opens the
        # latest meeting of the two clubs instead, which is wrong for any past season.
        d = parse_match(_page_data(f"{BASE}/match/{m['match_id']}"))
        if d["match_id"] != m["match_id"]:
            raise RuntimeError(f"FotMob served match {d['match_id']} for {m['match_id']}")
        return d
    return _cached(f"fotmob/v2/match_{m['match_id']}", None, build)


def load_shots(progress=None, season: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(shots, players) for every finished match of a season (None = current)."""
    shots, players = [], []
    done = [m for m in season_matches(season=season) if m["finished"]]
    for i, m in enumerate(done):
        d = match(m)
        if progress:
            progress(i + 1, len(done))
        opp = {d["home_id"]: d["away_id"], d["away_id"]: d["home_id"]}
        for s in d["shots"]:
            shots.append({**s, "match_id": d["match_id"], "round": m["round"],
                          "opp_id": opp.get(s["teamId"]), "home": s["teamId"] == d["home_id"]})
        for p in d["players"]:
            players.append({**p, "match_id": d["match_id"]})
    return pd.DataFrame(shots), pd.DataFrame(players)


# ---------- matching to FPL ----------

def norm(text: str | None) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z ]", "", text.lower().replace("-", " ")).strip()


TEAM_ALIASES = {"Man City": "Manchester City", "Man Utd": "Manchester United",
                "Spurs": "Tottenham Hotspur", "Nott'm Forest": "Nottingham Forest",
                "Newcastle": "Newcastle United", "Leeds": "Leeds United",
                "Brighton": "Brighton & Hove Albion", "Bournemouth": "AFC Bournemouth",
                "Hull City": "Hull City", "Wolves": "Wolverhampton Wanderers",
                "West Ham": "West Ham United"}


def map_teams(fpl_teams: pd.DataFrame, matches: list[dict]) -> dict[int, int]:
    """FotMob team id -> FPL team id, by name. Raises if any club is left unmatched."""
    fm = {}
    for m in matches:
        fm[m["home"]] = m["home_id"]
        fm[m["away"]] = m["away_id"]
    fm_norm = {norm(k): v for k, v in fm.items()}
    out, missing = {}, []
    for _, t in fpl_teams.iterrows():
        cands = [norm(TEAM_ALIASES.get(t["name"], t["name"])), norm(t["name"])]
        hit = next((fm_norm[c] for c in cands if c in fm_norm), None)
        if hit is None:
            hit = next((v for k, v in fm_norm.items() if cands[0] and (cands[0] in k or k in cands[0])), None)
        if hit is None:
            missing.append(t["name"])
        else:
            out[hit] = int(t["team_id"])
    if missing:
        raise RuntimeError(f"FotMob clubs not matched to FPL: {missing}")
    return out


def map_players(fpl_players: pd.DataFrame, fm_players: pd.DataFrame,
                team_map: dict[int, int]) -> pd.DataFrame:
    """FotMob player id -> FPL player id, within the same club, by name.

    Order of tests: full name; first + last; last name alone if unique at the club;
    FPL web_name equal to FotMob last name or full name. Returns one row per FotMob player
    with `fpl_id` (NaN when unmatched) and `rule`.
    """
    fm = (fm_players.groupby(["player_id"]).agg(name=("name", "first"), first=("first", "first"),
          last=("last", "first"), team_id=("team_id", "last"), apps=("match_id", "nunique"))
          .reset_index())
    fm["fpl_team"] = fm["team_id"].map(team_map)
    fpl = fpl_players.assign(full=lambda d: (d.first_name + " " + d.second_name).map(norm),
                             last=lambda d: d.second_name.map(norm),
                             web=lambda d: d.web_name.map(norm))
    rows = []
    for _, p in fm.iterrows():
        club = fpl[fpl.team_id == p.fpl_team]
        full, last = norm(p["name"]), norm(p["last"])
        fl = norm(f"{p['first'] or ''} {p['last'] or ''}")
        tests = [("full name", club.full == full), ("first + last", club.full == fl),
                 ("web name", (club.web == full) | (club.web == last)),
                 ("last name", club["last"].str.split().str[-1] == (last.split()[-1] if last else "#")),
                 ("name contained", club.full.map(lambda f: bool(full) and (full in f or f in full)))]
        fpl_id, rule = None, None
        for r, mask in tests:
            if mask.sum() == 1:
                fpl_id, rule = int(club[mask].player_id.iloc[0]), r
                break
        rows.append({"fotmob_id": int(p.player_id), "fotmob_name": p["name"], "fpl_team": p.fpl_team,
                     "apps": int(p.apps), "fpl_id": fpl_id, "rule": rule})
    return pd.DataFrame(rows)


MANUAL_MAP = cache.ROOT / "data" / "manual" / "fotmob_player_map.csv"
SHOTS_OUT = cache.PROCESSED_DIR / "shots.parquet"
MAP_OUT = cache.PROCESSED_DIR / "fotmob_player_map.parquet"


def build(progress=None) -> dict:
    """Fetch new finished matches, match players to FPL, write shots.parquet and the map.

    Hand-entered matches in data/manual/fotmob_player_map.csv win over the name rules.
    `zone` is the channel the shot came from, from the shooting team's view (see `side`).
    """
    shots, fm_players = load_shots(progress)
    teams = pd.read_parquet(cache.PROCESSED_DIR / "teams.parquet")
    players = pd.read_parquet(cache.PROCESSED_DIR / "players.parquet")
    tmap = map_teams(teams, season_matches())
    pmap = map_players(players, fm_players, tmap)
    if MANUAL_MAP.exists():
        manual = pd.read_csv(MANUAL_MAP).set_index("fotmob_name").fpl_id
        hit = pmap.fotmob_name.isin(manual.index)
        pmap.loc[hit, "fpl_id"] = pmap.loc[hit, "fotmob_name"].map(manual)
        pmap.loc[hit, "rule"] = "manual"
    shots = shots.assign(team_id=shots.teamId.map(tmap), opp_team_id=shots.opp_id.map(tmap),
                         fpl_id=shots.playerId.map(pmap.set_index("fotmob_id").fpl_id))
    shots["zone"] = side(shots.y)
    shots.to_parquet(SHOTS_OUT, index=False)
    pmap.to_parquet(MAP_OUT, index=False)
    return {"matches": int(shots.match_id.nunique()), "shots": len(shots),
            "players": len(pmap), "matched": int(pmap.fpl_id.notna().sum())}


def side(y: pd.Series) -> pd.Series:
    """Channel of a shot across the pitch, from the shooting team's view: thirds of the
    68 m width. FotMob's y = 0 is the attacking team's right touchline (checked on 2 Dec 2026:
    right wingers Saka and Mbeumo average y 28-29, left winger Doku 43). A shot from the
    attackers' right comes down the defending team's left.
    """
    return pd.cut(y, [-0.1, PITCH_W / 3, 2 * PITCH_W / 3, PITCH_W + 0.1],
                  labels=["right", "centre", "left"]).astype(str)
