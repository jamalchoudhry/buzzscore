"""NHL schedule API integration for fetching today's games."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from nst_game_scraper import scrape_games_for_date

logger = logging.getLogger(__name__)


def get_games_for_date(date: str) -> list[dict[str, Any]]:
    """
    Fetch NHL games for a specific date from Natural Stat Trick.
    
    Args:
        date: Date in YYYY-MM-DD format
    
    Returns:
        List of dictionaries with keys:
        - gamePk: int - NHL game ID
        - date: str - Game date (ISO format)
        - home_team: str - Home team abbreviation
        - away_team: str - Away team abbreviation
        - home_score: int - Home team score
        - away_score: int - Away team score
        - status: str - Game status (e.g., "Final", "Live", "Preview")
    """
    return scrape_games_for_date(date)


def get_todays_games() -> list[dict[str, Any]]:
    """
    Fetch today's NHL games from Natural Stat Trick.
    
    Returns:
        List of dictionaries with keys:
        - gamePk: int - NHL game ID
        - date: str - Game date (ISO format)
        - home_team: str - Home team abbreviation
        - away_team: str - Away team abbreviation
        - home_score: int - Home team score
        - away_score: int - Away team score
        - status: str - Game status (e.g., "Final", "Live", "Preview")
    """
    today = datetime.now().strftime("%Y-%m-%d")
    return get_games_for_date(today)
