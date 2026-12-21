"""CLI script to initialize SQLite and seed NBA data for the latest season."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data.etl import seed_initial_data  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed NBA CourtLens SQLite database.")
    parser.add_argument("--season", type=str, default=None, help="NBA season (e.g. 2025-26). Auto-detects if omitted.")
    parser.add_argument("--games", type=int, default=3, help="Number of recent games to fetch full play-by-play for.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    result = seed_initial_data(season=args.season, num_sample_games=args.games)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
