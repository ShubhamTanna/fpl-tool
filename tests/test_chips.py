import pandas as pd

from fpl.optimize.chips import available
from fpl.optimize import chip_strategy as cs

WINDOWS = [{"name": n, "start_event": a, "stop_event": b}
           for n in ("wildcard", "freehit", "bboost", "3xc") for a, b in ((2, 19), (20, 38))]


def test_available_drops_played_and_closed_copies():
    av = available(WINDOWS, {3: "3xc", 5: "wildcard"}, next_gw=13)
    got = set(zip(av.chip, av.start_gw, av.stop_gw))
    assert ("3xc", 13, 19) not in got and ("wildcard", 13, 19) not in got      # played
    assert ("3xc", 20, 38) in got and ("freehit", 13, 19) in got
    assert len(av) == 6
    assert len(available(WINDOWS, {}, next_gw=25)) == 4                        # first half closed


def test_wildcard_needs_four_players_and_a_real_gain():
    ok, reasons, _ = cs.wildcard_checks(replace=6, free_transfers=1, gain=12.0, weeks=5, cliff=False)
    assert ok and any("replaces 6" in r for r in reasons)
    assert not cs.wildcard_checks(3, 1, 20.0, 5, False)[0]          # free transfers can do it
    assert not cs.wildcard_checks(6, 1, 4.0, 5, False)[0]           # not worth a chip over the plan
    assert not cs.wildcard_checks(5, 5, 20.0, 5, False)[0]          # five banked transfers cover five changes


def test_freehit_wants_a_blank_or_disruption():
    assert cs.freehit_checks(changes=9, blanks=5, likely_starters=10, gain=12)[0]
    ok, _, warns = cs.freehit_checks(changes=9, blanks=0, likely_starters=15, gain=6)
    assert not ok and any("11 likely starters" in w for w in warns)
    assert not cs.freehit_checks(changes=2, blanks=6, likely_starters=9, gain=6)[0]


def test_benchboost_needs_starting_bench():
    assert cs.benchboost_checks([0.9, 0.9, 0.95, 0.8], bench_doubles=2, after_wc=False, gain=15)[0]
    assert cs.benchboost_checks([0.9, 0.9, 0.95, 0.8], bench_doubles=0, after_wc=True, gain=12)[0]
    ok, _, warns = cs.benchboost_checks([0.9, 0.9, 0.95, 0.0], 3, False, 9)
    assert not ok and warns


def test_triple_captain_wants_a_double_and_a_sure_starter():
    assert cs.triplecaptain_checks(start=0.95, lead=1.0, double=True, gain=10)[0]
    assert not cs.triplecaptain_checks(start=0.95, lead=1.0, double=False, gain=6)[0]
    assert not cs.triplecaptain_checks(start=0.6, lead=1.0, double=True, gain=8)[0]


def test_schedule_one_chip_per_week_and_forced_chips_played():
    options = {"fh": {15: 5.0, 16: 1.0}, "bb": {15: 10.0, 19: 14.0}, "tc": {}}
    out = cs.schedule(options, forced={"fh", "bb"})
    assert out == {"fh": 15, "bb": 19, "tc": None}
    clash = cs.schedule({"a": {15: 9.0}, "b": {15: 8.0, 16: 1.0}}, forced={"a", "b"})
    assert clash == {"a": 15, "b": 16}


def test_schedule_counts_wildcard_then_benchboost_synergy():
    options = {"wc": {20: 3.0, 21: 2.0}, "bb": {21: 5.0, 25: 6.0}}
    syn = lambda a: 4.0 if a["wc"] is not None and a["bb"] is not None and a["bb"] - a["wc"] in (1, 2) else 0.0
    assert cs.schedule(options, forced={"wc", "bb"}, synergy=syn) == {"wc": 20, "bb": 21}
