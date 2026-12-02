"""Past-season FotMob shots in the backtest's id space (season, FPL `code`, team_id, gw).

Clubs are matched by fixtures, not names: each FotMob match is paired with the FPL fixture
that kicked off at the same minute, and a FotMob club takes the FPL team id it shares most
kick-offs with. Players are matched within their club by name (FPL web_name against FotMob's
full name), and a name only counts if the two records played in mostly the same matches.
"""
import pandas as pd

from ..ingest import fotmob
from ..ingest.cache import PROCESSED_DIR

SEASONS = {"2023-24": "2023-2024", "2024-25": "2024-2025", "2025-26": "2025-2026"}
OUT = PROCESSED_DIR / "history_shots.parquet"
REPORT = PROCESSED_DIR / "history_shots_match.csv"


def _web_key(web: str) -> str:
    """'B.Fernandes' -> 'fernandes'; 'Gabriel Martinelli' stays whole."""
    return fotmob.norm(web.split(".")[-1])


def build_season(history: pd.DataFrame, season: str) -> tuple[pd.DataFrame, dict]:
    h = history[history.season == season]
    fm_season = SEASONS[season]
    shots, fm_players = fotmob.load_shots(season=fm_season)
    matches = pd.DataFrame(fotmob.season_matches(season=fm_season))
    matches = matches[matches.finished]

    # --- clubs, by kick-off minute
    fx = h[h.was_home].drop_duplicates("fixture_id")[["fixture_id", "gw", "team_id", "opponent_team_id", "kickoff_time"]]
    fx["ko"] = pd.to_datetime(fx.kickoff_time, utc=True).dt.floor("min")
    matches["ko"] = pd.to_datetime(matches.kickoff, utc=True).dt.floor("min")
    pair = matches.merge(fx, on="ko")
    votes = pd.concat([pair[["home_id", "team_id"]].set_axis(["fm", "fpl"], axis=1),
                       pair[["away_id", "opponent_team_id"]].set_axis(["fm", "fpl"], axis=1)])
    tmap = votes.value_counts().reset_index().drop_duplicates("fm").set_index("fm").fpl
    if tmap.nunique() != 20 or len(tmap) != 20:
        raise RuntimeError(f"{season}: club match by kick-off failed ({len(tmap)} clubs)")
    # each FotMob match -> FPL fixture and gw, now through the club ids
    matches["team_h"], matches["team_a"] = matches.home_id.map(tmap), matches.away_id.map(tmap)
    m2 = matches.merge(fx.rename(columns={"team_id": "team_h", "opponent_team_id": "team_a"}),
                       on=["team_h", "team_a"])[["match_id", "fixture_id", "gw"]]

    # --- players
    appear = h[h.minutes > 0][["code", "web_name", "team_id", "fixture_id"]]
    fmp = fm_players.merge(m2, on="match_id")
    fmp["fpl_team"] = fmp.team_id.map(tmap)
    rows = []
    for (fid, team), grp in fmp.groupby(["player_id", "fpl_team"]):
        name = fotmob.norm(grp.name.iloc[0])
        fixtures = set(grp.fixture_id)
        cand = appear[appear.team_id == team]
        best, best_overlap = None, 0.0
        for code, c in cand.groupby("code"):
            key = _web_key(c.web_name.iloc[0])
            if not key or key not in name:
                continue
            overlap = len(fixtures & set(c.fixture_id)) / len(fixtures)
            if overlap > best_overlap:
                best, best_overlap = code, overlap
        rows.append({"fotmob_id": fid, "fpl_team": team, "name": grp.name.iloc[0],
                     "code": best if best_overlap >= 0.6 else None, "overlap": best_overlap})
    pmap = pd.DataFrame(rows).sort_values("overlap", ascending=False).drop_duplicates("fotmob_id")
    pmap["rule"] = pmap.code.notna().map({True: "name", False: None})

    # Fallback for names spelled differently ("Bruno G." / "Bruno Guimaraes"): FotMob and FPL
    # both take xG from Opta, so a shooter's xG in each match is a fingerprint. Accept a club
    # mate whose per-match xG agrees within 10% (at least 0.03) in 80% of the matches he shot in.
    # (The two copies differ a little: 1.11 against 1.18 for one Kroupi match.)
    fm_xg = (shots[~shots.isOwnGoal.fillna(False).astype(bool)].merge(m2, on="match_id")
             .groupby(["playerId", "fixture_id"]).expectedGoals.sum())
    fpl_xg = h.groupby(["code", "fixture_id"]).expected_goals.sum()
    taken = set(pmap.code.dropna())
    for i, r in pmap[pmap.code.isna()].iterrows():
        if r.fotmob_id not in fm_xg.index.get_level_values(0):
            continue
        mine = fm_xg.loc[r.fotmob_id]
        if mine.sum() < 0.3:
            continue
        hits = []
        for code in appear[appear.team_id == r.fpl_team].code.unique():
            if code in taken:
                continue
            theirs = fpl_xg.loc[code].reindex(mine.index)
            if ((theirs - mine).abs() <= (0.1 * mine).clip(lower=0.03)).mean() >= 0.8:
                hits.append(code)
        if len(hits) == 1:
            pmap.loc[i, ["code", "rule"]] = [hits[0], "xG fingerprint"]
            taken.add(hits[0])

    s = shots.merge(m2, on="match_id")
    s = s.assign(season=season, team_id=s.teamId.map(tmap), opp_id=s.opp_id.map(tmap),
                 player_id=s.playerId.map(pmap.set_index("fotmob_id").code),
                 xg=s.expectedGoals, inside_box=s.isFromInsideBox, zone=fotmob.side(s.y))
    s = s[~s.isOwnGoal.fillna(False).astype(bool)]
    report = {"season": season, "fotmob_matches": len(matches), "matched_matches": int(m2.match_id.nunique()),
              "shots": len(s), "xg_matched_share": float(s[s.player_id.notna()].xg.sum() / s.xg.sum()),
              "players": len(pmap), "players_matched": int(pmap.code.notna().sum()),
              "by_fingerprint": int((pmap.rule == "xG fingerprint").sum())}
    keep = ["season", "match_id", "fixture_id", "gw", "team_id", "opp_id", "player_id", "playerName",
            "xg", "zone", "inside_box", "situation", "x", "y"]
    return s[keep], report


def build(history: pd.DataFrame) -> pd.DataFrame:
    parts, reports = [], []
    for season in SEASONS:
        s, r = build_season(history, season)
        parts.append(s)
        reports.append(r)
    out = pd.concat(parts, ignore_index=True)
    out.to_parquet(OUT, index=False)
    rep = pd.DataFrame(reports)
    rep.to_csv(REPORT, index=False)
    return rep
