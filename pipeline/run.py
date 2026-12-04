"""Full update: open-data CSV (if changed) -> Sala scrape (if new cutoff) -> build.

A failing source does not stop the others: the dashboard is rebuilt from whatever
is current, and the exit code is non-zero so the scheduler can flag it.

Usage: python -m pipeline.run [--force]
"""
from __future__ import annotations

import asyncio
import sys
import traceback

from . import build, fetch_cases, parse_cases, scrape_sala


def main(force: bool = False) -> int:
    failures = []
    try:
        if fetch_cases.fetch(force=force):
            parse_cases.main()
    except Exception:
        traceback.print_exc()
        failures.append("open-data CSV")
    try:
        asyncio.run(scrape_sala.scrape(force=force))
    except Exception:
        traceback.print_exc()
        failures.append("Sala scrape")
    build.main()
    if failures:
        print(f"WARNING: sources failed: {', '.join(failures)}; dashboard built from previous data")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(force="--force" in sys.argv))
