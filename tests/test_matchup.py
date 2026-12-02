import pandas as pd

from fpl.model.matchup import fixture_mult


def _shots():
    # two opponents; opp 1 concedes heavily from the left, opp 2 is league-like
    rows = []
    for m in range(6):
        rows += [{"player_id": 1, "position": "MID", "opp_id": 1 + m % 2, "match_id": m, "xg": 0.3, "zone": "left"},
                 {"player_id": 2, "position": "MID", "opp_id": 1 + m % 2, "match_id": m, "xg": 0.3, "zone": "centre"}]
        if m % 2 == 0:
            rows.append({"player_id": 2, "position": "MID", "opp_id": 1, "match_id": m, "xg": 0.6, "zone": "left"})
    return pd.DataFrame(rows)


def test_left_sided_player_gains_against_left_weak_opponent():
    pairs = pd.DataFrame({"player_id": [1, 2, 1, 9], "opp_id": [1, 1, 3, 1]})
    m = fixture_mult(_shots(), "zone", pairs, player_prior_xg=0.5, team_prior_matches=1)
    assert m[0] > 1 > m[1]          # left-sided gains, central loses, against the left-weak side
    assert m[2] == 1.0 and m[3] == 1.0   # unknown opponent or player: no change


def test_league_typical_profile_is_neutral():
    s = _shots()
    league = s.groupby("zone").xg.sum()
    typical = pd.DataFrame([{"player_id": 5, "position": "MID", "opp_id": 2, "match_id": 99, "xg": x * 1e-6, "zone": z}
                            for z, x in league.items()])
    pairs = pd.DataFrame({"player_id": [5], "opp_id": [1]})
    m = fixture_mult(pd.concat([s, typical]), "zone", pairs, player_prior_xg=1e9, team_prior_matches=1)
    assert abs(m[0] - 1) < 1e-6
