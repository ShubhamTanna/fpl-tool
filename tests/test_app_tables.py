"""The app must project from the same tables as the pipeline (odds included)."""
import re
from pathlib import Path

from fpl import pipeline


def test_app_projection_uses_pipeline_tables():
    src = (Path(__file__).resolve().parents[1] / "app" / "common.py").read_text()
    body = src[src.index("def _proj("):src.index("def gameweeks(")]
    assert "pipeline.TABLES" in body
    assert "odds" in pipeline.TABLES
    assert not re.search(r'for n in \("teams"', body)
