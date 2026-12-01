"""Team ID validation, app mode, and the messages shown when FPL cannot load a team."""
import requests

from fpl import config
from fpl.ingest.team import describe_fpl_error


def test_parse_team_id():
    assert config.parse_team_id("1234567") == (1234567, None)
    assert config.parse_team_id("  42 ") == (42, None)
    assert config.parse_team_id(None) == (None, None)
    assert config.parse_team_id("   ") == (None, None)
    for bad in ("abc", "12a", "-5", "1.5", "1e6", "12 34"):
        team, err = config.parse_team_id(bad)
        assert team is None and err, bad
    assert config.parse_team_id("0")[1]
    assert config.parse_team_id("123456789")[1]          # above the limit


def test_app_mode(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "read_env", lambda path=None: {})
    monkeypatch.delenv("APP_MODE", raising=False)
    assert config.app_mode() == "local"
    assert config.app_mode("public") == "public"
    assert config.app_mode(" PUBLIC ") == "public"
    assert config.app_mode("something else") == "local"
    monkeypatch.setenv("APP_MODE", "public")
    assert config.app_mode() == "public"


def test_default_team_id_ignores_bad_values(monkeypatch):
    monkeypatch.setattr(config, "read_env", lambda path=None: {})
    monkeypatch.setenv("FPL_TEAM_ID", "not a number")
    assert config.default_team_id() is None
    monkeypatch.setenv("FPL_TEAM_ID", "77")
    assert config.default_team_id() == 77


def _http_error(status: int, url: str) -> requests.HTTPError:
    r = requests.Response()
    r.status_code, r.url = status, url
    return requests.HTTPError(response=r)


def test_fpl_error_messages():
    base = "https://fantasy.premierleague.com/api/entry/5/"
    assert "No FPL team with ID 5" in describe_fpl_error(_http_error(404, base), 5, 10)
    assert "no squad for GW10" in describe_fpl_error(_http_error(404, base + "event/10/picks/"), 5, 10)
    assert "updating" in describe_fpl_error(_http_error(503, base), 5)
    assert "refused" in describe_fpl_error(_http_error(403, base), 5)
    assert "could not be reached" in describe_fpl_error(requests.ConnectionError("down"), 5)
    assert "could not be reached" in describe_fpl_error(requests.Timeout("slow"), 5)
