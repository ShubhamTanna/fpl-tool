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


def test_chip_plan_scores_on_made_up_squad():
    from fpl.optimize.chips import chip_plan
    from fpl.optimize.rules import Rules
    pos = ["GKP"] * 3 + ["DEF"] * 7 + ["MID"] * 7 + ["FWD"] * 4
    players = pd.DataFrame({"player_id": range(1, 22), "web_name": [f"p{i}" for i in range(1, 22)], "position": pos,
                            "team": [f"T{i % 10}" for i in range(1, 22)], "now_cost": 50, "status": "a"})
    proj = pd.DataFrame([{"player_id": i, "gw": g, "xp": float(i % 7 + 1), "position": pos[i - 1]}
                         for i in range(1, 22) for g in (5, 6)])
    squad = [1, 2, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 18, 19, 20]
    team = {"squad": squad, "bank": 0, "sell_price": {i: 50 for i in squad}}
    rules = Rules(squad_count={"GKP": 2, "DEF": 5, "MID": 5, "FWD": 3}, xi_min={"GKP": 1, "DEF": 3, "MID": 2, "FWD": 1},
                  xi_max={"GKP": 1, "DEF": 5, "MID": 5, "FWD": 3}, squad_size=15, xi_size=11, team_limit=3,
                  budget=1000, max_free_transfers=5, sell_fee=0.5)
    bb = chip_plan(team, proj, players, rules, [5, 6], "bboost", 5)
    xp5 = proj[proj.gw == 5].set_index("player_id").xp
    assert abs(bb["with"] - bb["without"] - xp5[bb["picks"][5]["bench"]].sum()) < 1e-9
    tc = chip_plan(team, proj, players, rules, [5, 6], "3xc", 5)
    assert abs(tc["gain"] - xp5[tc["picks"][5]["captain"]]) < 1e-9
    wc = chip_plan(team, proj, players, rules, [5, 6], "wildcard", 5)
    assert wc["weeks"] == [5, 6] and wc["gain"] >= -1e-9 and len(wc["squad"]) == 15
