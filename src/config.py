"""Global configuration and constants for NBA CourtLens."""

from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "nba_analytics.sqlite"
MODEL_PATH = DATA_DIR / "xfg_models.joblib"


def get_current_nba_season(today: date | None = None) -> str:
    """Return the active NBA season string (e.g. '2025-26').

    NBA regular seasons tip off in October; between Oct-Dec the season is
    YYYY-(YY+1), otherwise (YYYY-1)-YY.
    """
    ref = today or date.today()
    start_year = ref.year if ref.month >= 10 else ref.year - 1
    end_suffix = str(start_year + 1)[-2:]
    return f"{start_year}-{end_suffix}"


def get_available_seasons(num_seasons: int = 5, today: date | None = None) -> list[str]:
    """Return a descending list of recent NBA seasons."""
    ref = today or date.today()
    current_start = ref.year if ref.month >= 10 else ref.year - 1
    seasons = []
    for yr in range(current_start, current_start - num_seasons, -1):
        seasons.append(f"{yr}-{str(yr + 1)[-2:]}")
    return seasons


DEFAULT_SEASON = get_current_nba_season()
AVAILABLE_SEASONS = get_available_seasons(5)
DEFAULT_SEASON_TYPE = "Regular Season"

FEATURED_PLAYERS = [
    "Stephen Curry",
    "LeBron James",
    "Nikola Jokić",
    "Luka Dončić",
    "Shai Gilgeous-Alexander",
    "Victor Wembanyama",
]

# Resilient nba_api defaults
NBA_API_TIMEOUT = 30
NBA_API_DELAY_SECONDS = 0.75
NBA_API_MAX_RETRIES = 3

NBA_CUSTOM_HEADERS = {
    "Host": "stats.nba.com",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
    "Connection": "keep-alive",
}
