import pandas as pd

from fpl.ingest import fotmob


def _page():
    shot = {"id": 1, "teamId": 10, "playerId": 7, "playerName": "A B", "x": 95.0, "y": 10.0,
            "min": 5, "eventType": "Goal", "expectedGoals": 0.3, "situation": "RegularPlay",
            "isOwnGoal": False, "isFromInsideBox": True}
    p = {"id": 7, "name": "Ann Bee", "firstName": "Ann", "lastName": "Bee"}
    return {"general": {"matchId": "99", "matchRound": "4", "homeTeam": {"id": 10}, "awayTeam": {"id": 20}},
            "content": {"shotmap": {"shots": [shot]},
                        "lineup": {"homeTeam": {"id": 10, "starters": [p], "subs": []},
                                   "awayTeam": {"id": 20, "starters": [], "subs": []}}}}


def test_parse_match_keeps_shots_and_lineups():
    d = fotmob.parse_match(_page())
    assert d["match_id"] == 99 and d["round"] == 4
    assert d["shots"][0]["expectedGoals"] == 0.3
    assert d["players"][0] == {"player_id": 7, "name": "Ann Bee", "first": "Ann", "last": "Bee",
                               "team_id": 10, "starter": True}


def test_side_thirds_from_attackers_view():
    z = fotmob.side(pd.Series([0.0, 22.0, 34.0, 50.0, 68.0])).tolist()
    assert z == ["right", "right", "centre", "left", "left"]


def test_map_players_within_club():
    fpl = pd.DataFrame({"player_id": [1, 2], "first_name": ["Ann", "Ann"], "second_name": ["Bee", "Bee"],
                        "web_name": ["Bee", "Bee"], "team_id": [5, 6]})
    fm = pd.DataFrame({"player_id": [7], "name": ["Ann Bee"], "first": ["Ann"], "last": ["Bee"],
                       "team_id": [10], "match_id": [99]})
    out = fotmob.map_players(fpl, fm, {10: 6})
    assert out.fpl_id.tolist() == [2] and out.rule.tolist() == ["full name"]
