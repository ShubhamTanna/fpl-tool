"""Shot-profile matchups (Step 8): does a player's way of scoring meet a weakness of this opponent?

One method serves all three signals. Shots are put into categories:
  zone      right / centre / left channel, from the shooting team's view
  box       inside / outside the penalty box (long shots)
  setpiece  set piece (corners, free kicks, throw-ins; penalties excluded) / open play

For a player, `share` = how his xG splits across the categories (shrunk toward his position's
split). For an opponent, `R` = xG it concedes per match in each category relative to the league
(shrunk toward 1). The multiplier on his goals in that fixture is

    sum_c share_c * R_c  /  sum_c league_share_c * R_c

so a player with a league-typical profile gets 1.0 against everyone: the opponent's overall
weakness is already in the team defence rating, and this adds only the part that depends on
where the player's shots come from.

Every multiplier is display-free until the backtest accepts it (dials zone_matchup,
box_matchup, setpiece_matchup).
"""
import numpy as np
import pandas as pd

SET_PIECES = {"FromCorner", "SetPiece", "FreeKick", "ThrowInSetPiece"}
KINDS = ("zone", "box", "setpiece")


def categorise(shots: pd.DataFrame) -> pd.DataFrame:
    """Add the three category columns to a shot table with columns zone, inside_box, situation."""
    s = shots[shots.situation != "Penalty"].copy()   # penalties are a taker's job, not a matchup
    s["box"] = np.where(s.inside_box.astype(bool), "inside", "outside")
    s["setpiece"] = np.where(s.situation.isin(SET_PIECES), "set", "open")
    return s


def multipliers(shots: pd.DataFrame, kind: str, player_prior_xg: float = 3.0,
                team_prior_matches: float = 3.0) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """(player share table, opponent R table, league share) for one kind, from shots already played.

    shots: categorised, with player_id, position, opp_id, match_id, xg.
    Returns share indexed by player_id with one column per category, and R indexed by
    (opp_id, category).
    """
    league = shots.groupby(kind).xg.sum()
    league_share = league / league.sum()

    pos_share = shots.pivot_table(index="position", columns=kind, values="xg", aggfunc="sum").fillna(0)
    pos_share = pos_share.div(pos_share.sum(axis=1), axis=0)
    own = shots.pivot_table(index="player_id", columns=kind, values="xg", aggfunc="sum").fillna(0)
    pos = shots.groupby("player_id").position.first()
    prior = pos_share.reindex(pos.values).set_axis(own.index) * player_prior_xg
    share = (own + prior.reindex(columns=own.columns).fillna(0))
    share = share.div(share.sum(axis=1), axis=0)

    matches = shots.groupby("opp_id").match_id.nunique()
    per_match_league = league / shots.groupby("opp_id").match_id.nunique().sum()
    conc = shots.pivot_table(index="opp_id", columns=kind, values="xg", aggfunc="sum").fillna(0)
    # shrink: add team_prior_matches matches of league-average conceding
    k = team_prior_matches
    rate = (conc + k * per_match_league).div(matches + k, axis=0)
    R = (rate / per_match_league).stack().rename("R")
    return share, R, league_share


def fixture_mult(shots: pd.DataFrame, kind: str, pairs: pd.DataFrame, **kw) -> pd.Series:
    """Multiplier for each (player_id, opp_id) row of `pairs`. Players or opponents with no
    shots on record get 1.0."""
    if shots.empty:
        return pd.Series(1.0, index=pairs.index)
    share, R, league_share = multipliers(shots, kind, **kw)
    cats = list(league_share.index)
    Rw = R.unstack().reindex(columns=cats).fillna(1.0)
    norm = (Rw * league_share).sum(axis=1)                      # per opponent
    num = (share.reindex(columns=cats).fillna(0) @ Rw.T)        # player x opponent
    ratio = num / norm
    p = pairs.player_id.to_numpy()
    o = pairs.opp_id.to_numpy()
    rows = ratio.index.get_indexer(p)
    cols = ratio.columns.get_indexer(o)
    vals = np.where((rows >= 0) & (cols >= 0), ratio.to_numpy()[np.maximum(rows, 0), np.maximum(cols, 0)], 1.0)
    return pd.Series(vals, index=pairs.index)
