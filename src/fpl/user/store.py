"""Where a user's drafts and boosts are kept.

FileStore     JSON files in data/user/ (never committed). Used when the app runs locally.
SessionStore  the visitor's own session only. Used on the hosted app: nothing is written to the
              server, and the data is gone when the browser tab closes unless downloaded.
Both offer load(name, default) and save(name, data). to_json / from_json back the Download and
Upload buttons.
"""
import copy
import json
from collections.abc import MutableMapping
from pathlib import Path

from ..config import ROOT

USER_DIR = ROOT / "data" / "user"
MAX_UPLOAD_BYTES = 2_000_000


class FileStore:
    def __init__(self, folder: Path = USER_DIR):
        self.folder = folder

    def load(self, name: str, default):
        path = self.folder / f"{name}.json"
        return json.loads(path.read_text()) if path.exists() else copy.deepcopy(default)

    def save(self, name: str, data) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = self.folder / f"{name}.json.tmp"
        tmp.write_text(json.dumps(data, indent=1))
        tmp.replace(self.folder / f"{name}.json")   # write-then-rename: a crash cannot leave half a file

    def mtime(self, name: str) -> float:
        path = self.folder / f"{name}.json"
        return path.stat().st_mtime if path.exists() else 0.0


class SessionStore:
    """Keeps data in a per-visitor mapping (st.session_state). Copies on the way in and out, so a
    page that edits what it loaded cannot change the stored copy by accident."""

    def __init__(self, state: MutableMapping, prefix: str = "user_store_"):
        self.state, self.prefix = state, prefix

    def load(self, name: str, default):
        return copy.deepcopy(self.state.get(self.prefix + name, default))

    def save(self, name: str, data) -> None:
        self.state[self.prefix + name] = copy.deepcopy(data)


def to_json(data) -> bytes:
    return json.dumps(data, indent=1).encode()


def from_json(raw: bytes):
    """Parse an uploaded file. Raises ValueError with a readable message."""
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("The file is too large to be a drafts or boosts file.")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"The file is not valid JSON ({e}).") from None
