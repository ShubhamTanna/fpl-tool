import pandas as pd

from fpl.ingest.odds import implied_goals, match_fixtures


def test_implied_goals_recovers_poisson_rates():
    # odds built from lam_h 1.8, lam_a 1.1 with no margin: p_home .5385 p_draw .2309 p_away .2306 p_over .5310
    o = pd.DataFrame({"AvgH": [1 / 0.5385], "AvgD": [1 / 0.2309], "AvgA": [1 / 0.2306],
                      "Avg>2.5": [1 / 0.5310], "Avg<2.5": [1 / 0.4690]})
    r = implied_goals(o).iloc[0]
    assert abs(r.lam_h - 1.8) <= 0.06 and abs(r.lam_a - 1.1) <= 0.06


def test_margin_removed():
    o = pd.DataFrame({"AvgH": [1.9], "AvgD": [3.5], "AvgA": [4.0], "Avg>2.5": [1.8], "Avg<2.5": [2.0]})
    r = implied_goals(o).iloc[0]
    assert abs(r.p_home + r.p_draw + r.p_away - 1) < 1e-9


def test_clubs_matched_by_date_not_name():
    odds = pd.DataFrame({"Date": ["01/01/2026", "02/01/2026", "03/01/2026"],
                         "HomeTeam": ["Reds", "Blues", "Greens"], "AwayTeam": ["Blues", "Greens", "Reds"]})
    fx = pd.DataFrame({"fixture_id": [1, 2, 3], "team_h": [7, 9, 5], "team_a": [9, 5, 7],
                       "kickoff_time": ["2026-01-01T15:00Z", "2026-01-02T15:00Z", "2026-01-03T15:00Z"]})
    out = match_fixtures(odds, fx)
    assert out.fixture_id.tolist() == [1, 2, 3] and out.team_h.tolist() == [7, 9, 5]
