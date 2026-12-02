import pandas as pd

from fpl.optimize.chips import available, chip_table

WINDOWS = [{"name": n, "start_event": a, "stop_event": b}
           for n in ("wildcard", "freehit", "bboost", "3xc") for a, b in ((2, 19), (20, 38))]


def test_available_drops_played_and_closed_copies():
    av = available(WINDOWS, {3: "3xc", 5: "wildcard"}, next_gw=13)
    got = set(zip(av.chip, av.start_gw, av.stop_gw))
    assert ("3xc", 13, 19) not in got and ("wildcard", 13, 19) not in got      # played
    assert ("3xc", 20, 38) in got and ("freehit", 13, 19) in got
    assert len(av) == 6
    assert len(available(WINDOWS, {}, next_gw=25)) == 4                        # first half closed


def test_chip_table_values_only_inside_window():
    values = pd.DataFrame({"gw": [18, 19, 20], "bboost": [5.0, 9.0, 12.0]})
    av = pd.DataFrame({"chip": ["bboost", "bboost"], "start_gw": [18, 20], "stop_gw": [19, 38]})
    t = chip_table(values, av).set_index("Window")
    assert pd.isna(t.loc["GW18-19", "GW20"]) and t.loc["GW18-19", "Best week"] == "GW19"
    assert bool(t.loc["GW18-19", "Expires in view"]) and not bool(t.loc["GW20-38", "Expires in view"])
    assert t.loc["GW20-38", "Best gain"] == 12.0
