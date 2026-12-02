import pandas as pd

from fpl.insights.grade import best_xi_xp, letter


def test_best_xi_picks_formation_and_doubles_captain():
    rows = ([("GKP", 3.0), ("GKP", 9.0)] + [("DEF", 1.0)] * 5 + [("MID", 5.0)] * 5 + [("FWD", 2.0)] * 3)
    sq = pd.DataFrame(rows, columns=["position", "xp"])
    # best: 1 GKP (9), 3 DEF, 5 MID, 2 FWD = 9 + 3 + 25 + 4 = 41, captain the keeper +9
    assert best_xi_xp(sq) == 50.0


def test_letter_bands():
    assert [letter(x) for x in (0, 9.9, 10, 29.9, 30, 59.9, 60, 79.9, 80, 99.9)] == list("AABBCCDDEE")
