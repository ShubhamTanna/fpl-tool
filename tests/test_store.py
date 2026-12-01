"""Drafts and boosts storage: the per-visitor session store, the local file store, and JSON files."""
import pytest

from fpl.user import boosts as bo
from fpl.user.store import FileStore, SessionStore, from_json, to_json


def test_session_store_keeps_visitors_apart():
    alice, bob = {}, {}
    SessionStore(alice).save("drafts", [{"id": 1}])
    assert SessionStore(alice).load("drafts", []) == [{"id": 1}]
    assert SessionStore(bob).load("drafts", []) == []          # another visitor sees nothing


def test_session_store_copies_in_and_out():
    state = {}
    s = SessionStore(state)
    data = [{"id": 1, "name": "a"}]
    s.save("drafts", data)
    data[0]["name"] = "changed after saving"
    loaded = s.load("drafts", [])
    loaded[0]["name"] = "changed after loading"
    assert s.load("drafts", []) == [{"id": 1, "name": "a"}]


def test_session_store_default_is_not_shared():
    s = SessionStore({})
    first = s.load("boosts", [])
    first.append("x")
    assert s.load("boosts", []) == []


def test_file_store_round_trip(tmp_path):
    f = FileStore(tmp_path)
    assert f.load("drafts", []) == []
    f.save("drafts", [{"id": 1}])
    assert f.load("drafts", []) == [{"id": 1}]
    assert not list(tmp_path.glob("*.tmp"))


def test_json_round_trip_and_bad_files():
    log, _ = bo.add([], 7, "Player", "output", 1.2, 11, 13, "eye test")
    assert from_json(to_json(log)) == log
    assert bo.validate(from_json(to_json(log))) == []
    with pytest.raises(ValueError):
        from_json(b"not json {")
    with pytest.raises(ValueError):
        from_json(b"\xff\xfe")
    with pytest.raises(ValueError):
        from_json(b" " * 3_000_000)
    assert bo.validate([{"id": 1}])
    assert bo.validate([{**log[0], "value": 9.0}])
