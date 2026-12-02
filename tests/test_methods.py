import pandas as pd

from fpl.backtest.methods import diff_ci


def test_diff_ci_estimate_and_interval():
    a = pd.DataFrame({"season": "s", "gw": [1, 2, 3, 4] * 5, "x": [3.0] * 20})
    b = pd.DataFrame({"season": "s", "gw": [1, 2, 3, 4] * 5, "x": [1.0] * 20})
    d, lo, hi = diff_ci(a, b, "x", n=200)
    assert d == 2.0 and lo == 2.0 and hi == 2.0
