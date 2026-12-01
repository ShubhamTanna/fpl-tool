"""Daily data refresh, run by .github/workflows/refresh-data.yml (and runnable by hand).

1. Rebuild the FPL tables and projections. pipeline.refresh() picks the path:
     quick  no new finished matches: 2 requests (prices, news, fixtures) plus cached histories
     full   new matches finished: every player's match history again (one request per player)
2. Re-scan the top 1,000 managers once per finished gameweek (about 1,020 requests).
3. Print what ran and how long it took.

All requests go through the cache in src/fpl/ingest/cache.py, spaced at least one second apart.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fpl import pipeline  # noqa: E402


def main() -> None:
    t0 = time.monotonic()
    info = pipeline.refresh(lambda i, n: print(f"  player histories {i}/{n}", flush=True) if i % 100 == 0 else None)
    t1 = time.monotonic()
    print(f"Data: {'full' if info['full_history'] else 'quick'} path, {info['players']} players, "
          f"{info['matches']} matches, next GW{info['next_gw']} ({t1 - t0:.0f}s)", flush=True)

    done, meta = pipeline.last_finished_gw(), pipeline.read_meta()
    if meta.get("template_gw", 0) < done:
        n = pipeline.rebuild_template(progress=lambda i, n: print(f"  top managers {i}/{n}", flush=True)
                                      if i % 100 == 0 else None)
        print(f"Template: re-scanned {n} managers for GW{done} ({time.monotonic() - t1:.0f}s)", flush=True)
    else:
        print(f"Template: already from GW{meta['template_gw']}, not re-scanned", flush=True)
    print(f"Total {time.monotonic() - t0:.0f}s. {pipeline.read_meta()}")


if __name__ == "__main__":
    main()
