"""Settings: app mode, the optional local team ID, and team ID validation.

APP_MODE
  "local"   (default) the app runs on one person's machine: drafts and boosts are saved to
            data/user/, the Refresh data button is shown, and FPL_TEAM_ID from .env may
            pre-fill the team ID box.
  "public"  the hosted app: drafts and boosts live only in each visitor's session, there is no
            refresh button (a scheduled job refreshes the data), and no team ID is pre-filled.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODES = ("local", "public")
MAX_TEAM_ID = 99_999_999      # FPL team IDs are positive integers well below this


def read_env(path: Path = ROOT / ".env") -> dict[str, str]:
    """KEY=VALUE lines; blank lines and # comments are skipped."""
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def app_mode(secret: str | None = None) -> str:
    """The mode from (in order) a Streamlit secret, the APP_MODE environment variable, .env, else local."""
    value = (secret or os.environ.get("APP_MODE") or read_env().get("APP_MODE") or "local").strip().lower()
    return value if value in MODES else "local"


def default_team_id() -> int | None:
    """FPL_TEAM_ID from the environment or .env, used only to pre-fill the box when running locally."""
    team, err = parse_team_id(os.environ.get("FPL_TEAM_ID") or read_env().get("FPL_TEAM_ID"))
    return None if err else team


def parse_team_id(text) -> tuple[int | None, str | None]:
    """(team ID, None) for valid input, (None, None) for empty input, (None, message) otherwise."""
    if text is None:
        return None, None
    s = str(text).strip()
    if not s:
        return None, None
    if not s.isdigit():
        return None, "The team ID is a number: the digits after /entry/ in the address of your Points page."
    value = int(s)
    if not 1 <= value <= MAX_TEAM_ID:
        return None, f"The team ID must be between 1 and {MAX_TEAM_ID:,}."
    return value, None
