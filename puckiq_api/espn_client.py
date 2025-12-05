import logging
from typing import Dict, Any
import requests

from .config import ESPN_BASE_URL, ESPN_TEAM_MAP
from .cache import get_cached_espn_logos, set_cached_espn_logos

logger = logging.getLogger(__name__)


def get_espn_teams() -> Dict[str, Any]:
    """Fetch NHL teams from ESPN API. Returns empty dict on error."""
    try:
        url = f"{ESPN_BASE_URL}/teams"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Error fetching ESPN teams: {e}", exc_info=True)
        return {}


def get_espn_team_logos() -> Dict[str, str]:
    """Get ESPN team logos with caching. Returns empty dict on error."""
    # Check cache first
    cached = get_cached_espn_logos()
    if cached is not None:
        logger.debug("Using cached ESPN team logos")
        return cached
    
    # Fetch fresh data
    logger.info("Refreshing ESPN team logos cache")
    team_logos = {}
    
    try:
        teams_data = get_espn_teams()
        if teams_data and "sports" in teams_data:
            for sport in teams_data.get("sports", []):
                for league in sport.get("leagues", []):
                    for team in league.get("teams", []):
                        team_info = team.get("team", {})
                        abbrev = team_info.get("abbreviation", "")
                        abbrev = ESPN_TEAM_MAP.get(abbrev, abbrev)
                        
                        logos = team_info.get("logos", [])
                        logo_url = ""
                        for logo in logos:
                            if "scoreboard" in logo.get("rel", []):
                                logo_url = logo.get("href", "")
                                break
                        if not logo_url and logos:
                            logo_url = logos[0].get("href", "")
                        
                        if logo_url:
                            team_logos[abbrev] = logo_url
        
        set_cached_espn_logos(team_logos)
        logger.info(f"Cached {len(team_logos)} team logos")
    except Exception as e:
        logger.warning(f"Could not fetch team logos: {e}", exc_info=True)
        # Return stale cache if available
        stale = get_cached_espn_logos()
        if stale:
            logger.info("Using stale cache due to fetch error")
            return stale
        return {}
    
    return team_logos

