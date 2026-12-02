"""FPL API fetchers (all cached through cache.fetch_json)."""
import json

from .cache import PROCESSED_DIR, fetch_json

BASE = "https://fantasy.premierleague.com/api/"


def bootstrap(max_age_hours: float = 6.0) -> dict:
    return fetch_json("bootstrap-static", BASE + "bootstrap-static/", max_age_hours)


def fixtures(max_age_hours: float = 6.0) -> list:
    return fetch_json("fixtures", BASE + "fixtures/", max_age_hours)


def element_summary(player_id: int, max_age_hours: float = 24.0) -> dict:
    return fetch_json(
        f"element-summary/{player_id}",
        f"{BASE}element-summary/{player_id}/",
        max_age_hours,
    )


RULES_SNAPSHOT = PROCESSED_DIR / "game_rules.json"


def save_game_rules(boot: dict) -> None:
    """Keep the scoring and squad rules from bootstrap-static on disk, so the app can start
    without reaching FPL. The data pipeline rewrites this file on every refresh."""
    keep = {"scoring": boot["game_config"]["scoring"], "game_settings": boot["game_settings"],
            "element_types": boot["element_types"],
            "chips": [{k: c[k] for k in ("name", "start_event", "stop_event")} for c in boot.get("chips", [])]}
    RULES_SNAPSHOT.write_text(json.dumps(keep, indent=1, sort_keys=True))


def game_rules() -> dict:
    """Scoring ("scoring"), squad rules ("game_settings") and positions ("element_types"), as FPL
    publishes them: from the snapshot the pipeline wrote, or live from FPL if there is none."""
    if RULES_SNAPSHOT.exists():
        return json.loads(RULES_SNAPSHOT.read_text())
    boot = bootstrap()
    return {"scoring": boot["game_config"]["scoring"], "game_settings": boot["game_settings"],
            "element_types": boot["element_types"],
            "chips": [{k: c[k] for k in ("name", "start_event", "stop_event")} for c in boot.get("chips", [])]}
