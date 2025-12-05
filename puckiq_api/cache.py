import logging
from datetime import datetime
from typing import Dict, Optional
import pandas as pd

from .config import GAME_CACHE_TTL, ESPN_LOGOS_CACHE_TTL

logger = logging.getLogger(__name__)

# Game cache
_game_cache: Dict[int, pd.DataFrame] = {}
_game_cache_time: Dict[int, datetime] = {}

# ESPN logos cache
_espn_logos_cache: Dict[str, str] = {}
_espn_logos_cache_time: Optional[datetime] = None


def get_cached_game(game_id: int) -> Optional[pd.DataFrame]:
    """Get cached game data if available and not expired."""
    now = datetime.now()
    if game_id in _game_cache:
        cache_time = _game_cache_time.get(game_id)
        if cache_time and (now - cache_time).total_seconds() < GAME_CACHE_TTL:
            logger.info(f"Using cached data for game {game_id}")
            return _game_cache[game_id].copy()
    return None


def set_cached_game(game_id: int, data: pd.DataFrame) -> None:
    """Cache game data."""
    _game_cache[game_id] = data.copy()
    _game_cache_time[game_id] = datetime.now()


def get_cached_espn_logos() -> Optional[Dict[str, str]]:
    """Get cached ESPN logos if available and not expired."""
    now = datetime.now()
    if (_espn_logos_cache_time is None or 
        (now - _espn_logos_cache_time).total_seconds() > ESPN_LOGOS_CACHE_TTL or
        not _espn_logos_cache):
        return None
    return _espn_logos_cache.copy()


def set_cached_espn_logos(logos: Dict[str, str]) -> None:
    """Cache ESPN logos."""
    global _espn_logos_cache, _espn_logos_cache_time
    _espn_logos_cache = logos
    _espn_logos_cache_time = datetime.now()

