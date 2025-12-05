"""
NHL API Client

This module provides a client for interacting with the official NHL APIs:
- api-web.nhle.com (Web API)
- api.nhle.com/stats/rest (Stats API)

Documentation: See NHL API documentation for endpoint details.
"""

import logging
from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime, date, timedelta
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

# Base URLs
NHL_WEB_BASE_URL = "https://api-web.nhle.com"
NHL_STATS_BASE_URL = "https://api.nhle.com/stats/rest"

# Default language for stats API
DEFAULT_LANG = "en"

# Game types
GAME_TYPE_REGULAR = 2
GAME_TYPE_PLAYOFFS = 3

# Rate limiting constants
MIN_REQUEST_INTERVAL = 2.0  # Minimum seconds between requests to same endpoint
CACHE_TTL_LIVE = 5  # Cache TTL for live game data (seconds)
CACHE_TTL_STATIC = 60  # Cache TTL for static data (seconds)


class NHLClient:
    """Client for NHL APIs with retry logic, rate limiting, and caching."""
    
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.session = requests.Session()
        
        # Rate limiting: track last request time per endpoint
        self._last_request_time: Dict[str, float] = {}
        
        # Caching: store responses with timestamps
        self._cache: Dict[str, Tuple[Dict, float]] = {}
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
    
    def _get_cache_key(self, url: str, params: Optional[Dict] = None) -> str:
        """Generate cache key from URL and params."""
        if params:
            param_str = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
            return f"{url}?{param_str}"
        return url
    
    def _get_cached(self, cache_key: str, ttl: int) -> Optional[Dict]:
        """Get cached response if available and not expired."""
        if cache_key in self._cache:
            data, timestamp = self._cache[cache_key]
            age = time.time() - timestamp
            if age < ttl:
                logger.debug(f"Cache hit for {cache_key} (age: {age:.1f}s)")
                return data
            else:
                # Expired, remove from cache
                del self._cache[cache_key]
        return None
    
    def _set_cached(self, cache_key: str, data: Dict) -> None:
        """Cache a response."""
        self._cache[cache_key] = (data, time.time())
        # Clean old cache entries (keep last 100)
        if len(self._cache) > 100:
            oldest_key = min(self._cache.keys(), key=lambda k: self._cache[k][1])
            del self._cache[oldest_key]
    
    def _throttle_request(self, endpoint_key: str) -> None:
        """Throttle requests to prevent rate limiting."""
        now = time.time()
        if endpoint_key in self._last_request_time:
            last_time = self._last_request_time[endpoint_key]
            elapsed = now - last_time
            if elapsed < MIN_REQUEST_INTERVAL:
                sleep_time = MIN_REQUEST_INTERVAL - elapsed
                logger.debug(f"Throttling request to {endpoint_key}, sleeping {sleep_time:.2f}s")
                time.sleep(sleep_time)
        self._last_request_time[endpoint_key] = time.time()
    
    def _get(self, url: str, params: Optional[Dict] = None, cache_ttl: int = CACHE_TTL_LIVE) -> Optional[Dict]:
        """
        Make a GET request with rate limiting and caching.
        
        Args:
            url: URL to fetch
            params: Query parameters
            cache_ttl: Cache TTL in seconds (default: 5 for live data)
        """
        cache_key = self._get_cache_key(url, params)
        endpoint_key = url.split('?')[0]  # Use base URL for throttling
        
        # Check cache first
        cached = self._get_cached(cache_key, cache_ttl)
        if cached is not None:
            return cached
        
        # Throttle request
        self._throttle_request(endpoint_key)
        
        # Make request
        try:
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            
            # Cache successful response
            self._set_cached(cache_key, data)
            
            return data
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching {url}: {e}")
            # Return stale cache if available
            stale = self._get_cached(cache_key, cache_ttl * 10)  # Allow stale cache up to 10x TTL
            if stale:
                logger.warning(f"Using stale cache for {url}")
                return stale
            return None
    
    # ==================== Web API Methods ====================
    
    def get_schedule(self, date_str: Optional[str] = None) -> Optional[Dict]:
        """
        Get schedule for a specific date or current schedule.
        
        Args:
            date_str: Date in YYYY-MM-DD format. If None, gets current schedule.
        
        Returns:
            Schedule data or None on error.
        """
        if date_str:
            url = f"{NHL_WEB_BASE_URL}/v1/schedule/{date_str}"
        else:
            url = f"{NHL_WEB_BASE_URL}/v1/schedule/now"
        return self._get(url)
    
    def get_scoreboard(self, use_cache: bool = True) -> Optional[Dict]:
        """
        Get current scoreboard.
        
        Args:
            use_cache: Whether to use cached data (default: True)
        """
        url = f"{NHL_WEB_BASE_URL}/v1/scoreboard/now"
        if use_cache:
            return self._get(url, cache_ttl=CACHE_TTL_LIVE)
        else:
            cache_key = self._get_cache_key(url)
            if cache_key in self._cache:
                del self._cache[cache_key]
            return self._get(url, cache_ttl=0)
    
    def is_game_live(self, game_data: Dict) -> bool:
        """
        Check if a game is currently live based on game data.
        
        Args:
            game_data: Game data from boxscore or schedule
        
        Returns:
            True if game is live, False otherwise
        """
        if not game_data:
            return False
        
        # Check gameState
        game_state = game_data.get('gameState', '').upper()
        if game_state in ['LIVE', 'IN_PROGRESS', 'IN PROGRESS']:
            return True
        
        # Check period
        period = game_data.get('period', {})
        if isinstance(period, dict):
            period_num = period.get('number', 0)
            period_type = period.get('type', '').upper()
            # If period > 0 and not FINAL, likely live
            if period_num > 0 and period_type != 'FINAL':
                return True
        
        # Check status field (alternative structure)
        status = game_data.get('status', {}).get('abstractGameState', '').upper()
        if status == 'LIVE':
            return True
        
        return False
    
    def get_game_state(self, game_data: Dict) -> str:
        """
        Get game state string from game data.
        
        Args:
            game_data: Game data from boxscore or schedule
        
        Returns:
            Game state string (e.g., "LIVE", "FINAL", "PREVIEW")
        """
        if not game_data:
            return "UNKNOWN"
        
        # Try gameState first
        game_state = game_data.get('gameState', '')
        if game_state:
            return game_state.upper()
        
        # Try status.abstractGameState
        status = game_data.get('status', {})
        if isinstance(status, dict):
            abstract_state = status.get('abstractGameState', '')
            if abstract_state:
                return abstract_state.upper()
        
        # Check period
        period = game_data.get('period', {})
        if isinstance(period, dict):
            period_type = period.get('type', '').upper()
            if period_type == 'FINAL':
                return "FINAL"
            period_num = period.get('number', 0)
            if period_num > 0:
                return "LIVE"
        
        return "PREVIEW"
    
    def get_daily_scores(self, date_str: Optional[str] = None) -> Optional[Dict]:
        """
        Get daily scores for a specific date or current scores.
        
        Args:
            date_str: Date in YYYY-MM-DD format. If None, gets current scores.
        """
        if date_str:
            url = f"{NHL_WEB_BASE_URL}/v1/score/{date_str}"
        else:
            url = f"{NHL_WEB_BASE_URL}/v1/score/now"
        return self._get(url)
    
    def get_game_boxscore(self, game_id: int, use_cache: bool = True) -> Optional[Dict]:
        """
        Get boxscore for a specific game.
        
        Args:
            game_id: Game ID (e.g., 2023020204)
            use_cache: Whether to use cached data (default: True)
        """
        url = f"{NHL_WEB_BASE_URL}/v1/gamecenter/{game_id}/boxscore"
        if use_cache:
            return self._get(url, cache_ttl=CACHE_TTL_LIVE)
        else:
            # Bypass cache for fresh data
            cache_key = self._get_cache_key(url)
            if cache_key in self._cache:
                del self._cache[cache_key]
            return self._get(url, cache_ttl=0)
    
    def get_game_play_by_play(self, game_id: int, use_cache: bool = True) -> Optional[Dict]:
        """
        Get play-by-play for a specific game.
        
        Args:
            game_id: Game ID
            use_cache: Whether to use cached data (default: True)
        """
        url = f"{NHL_WEB_BASE_URL}/v1/gamecenter/{game_id}/play-by-play"
        if use_cache:
            return self._get(url, cache_ttl=CACHE_TTL_LIVE)
        else:
            # Bypass cache for fresh data
            cache_key = self._get_cache_key(url)
            if cache_key in self._cache:
                del self._cache[cache_key]
            return self._get(url, cache_ttl=0)
    
    def get_game_landing(self, game_id: int) -> Optional[Dict]:
        """
        Get landing page data for a specific game.
        
        Args:
            game_id: Game ID
        """
        url = f"{NHL_WEB_BASE_URL}/v1/gamecenter/{game_id}/landing"
        return self._get(url)
    
    def get_standings(self, date_str: Optional[str] = None) -> Optional[Dict]:
        """
        Get standings for a specific date or current standings.
        
        Args:
            date_str: Date in YYYY-MM-DD format. If None, gets current standings.
        """
        if date_str:
            url = f"{NHL_WEB_BASE_URL}/v1/standings/{date_str}"
        else:
            url = f"{NHL_WEB_BASE_URL}/v1/standings/now"
        return self._get(url)
    
    def get_team_roster(self, team: str, season: Optional[str] = None) -> Optional[Dict]:
        """
        Get team roster.
        
        Args:
            team: Three-letter team code (e.g., "TOR")
            season: Season in YYYYYYYY format. If None, gets current roster.
        """
        if season:
            url = f"{NHL_WEB_BASE_URL}/v1/roster/{team}/{season}"
        else:
            url = f"{NHL_WEB_BASE_URL}/v1/roster/{team}/current"
        return self._get(url)
    
    def get_team_schedule(self, team: str, season: Optional[str] = None) -> Optional[Dict]:
        """
        Get team schedule.
        
        Args:
            team: Three-letter team code
            season: Season in YYYYYYYY format. If None, gets current season schedule.
        """
        if season:
            url = f"{NHL_WEB_BASE_URL}/v1/club-schedule-season/{team}/{season}"
        else:
            url = f"{NHL_WEB_BASE_URL}/v1/club-schedule-season/{team}/now"
        return self._get(url)
    
    def get_team_stats(self, team: str, season: Optional[str] = None, 
                      game_type: int = GAME_TYPE_REGULAR) -> Optional[Dict]:
        """
        Get team stats.
        
        Args:
            team: Three-letter team code
            season: Season in YYYYYYYY format. If None, gets current stats.
            game_type: 2 for regular season, 3 for playoffs
        """
        if season:
            url = f"{NHL_WEB_BASE_URL}/v1/club-stats/{team}/{season}/{game_type}"
        else:
            url = f"{NHL_WEB_BASE_URL}/v1/club-stats/{team}/now"
        return self._get(url)
    
    def get_player_info(self, player_id: int) -> Optional[Dict]:
        """
        Get player information.
        
        Args:
            player_id: Player ID (e.g., 8478402)
        """
        url = f"{NHL_WEB_BASE_URL}/v1/player/{player_id}/landing"
        return self._get(url)
    
    def get_player_game_log(self, player_id: int, season: Optional[str] = None,
                           game_type: int = GAME_TYPE_REGULAR) -> Optional[Dict]:
        """
        Get player game log.
        
        Args:
            player_id: Player ID
            season: Season in YYYYYYYY format. If None, gets current game log.
            game_type: 2 for regular season, 3 for playoffs
        """
        if season:
            url = f"{NHL_WEB_BASE_URL}/v1/player/{player_id}/game-log/{season}/{game_type}"
        else:
            url = f"{NHL_WEB_BASE_URL}/v1/player/{player_id}/game-log/now"
        return self._get(url)
    
    def get_skater_leaders(self, season: Optional[str] = None, game_type: int = GAME_TYPE_REGULAR,
                          categories: Optional[str] = None, limit: Optional[int] = None) -> Optional[Dict]:
        """
        Get skater stats leaders.
        
        Args:
            season: Season in YYYYYYYY format. If None, gets current leaders.
            game_type: 2 for regular season, 3 for playoffs
            categories: Comma-separated categories (e.g., "goals,assists")
            limit: Limit number of results (-1 for all)
        """
        if season:
            url = f"{NHL_WEB_BASE_URL}/v1/skater-stats-leaders/{season}/{game_type}"
        else:
            url = f"{NHL_WEB_BASE_URL}/v1/skater-stats-leaders/current"
        
        params = {}
        if categories:
            params["categories"] = categories
        if limit is not None:
            params["limit"] = limit
        
        return self._get(url, params=params)
    
    def get_goalie_leaders(self, season: Optional[str] = None, game_type: int = GAME_TYPE_REGULAR,
                          categories: Optional[str] = None, limit: Optional[int] = None) -> Optional[Dict]:
        """
        Get goalie stats leaders.
        
        Args:
            season: Season in YYYYYYYY format. If None, gets current leaders.
            game_type: 2 for regular season, 3 for playoffs
            categories: Comma-separated categories (e.g., "wins")
            limit: Limit number of results (-1 for all)
        """
        if season:
            url = f"{NHL_WEB_BASE_URL}/v1/goalie-stats-leaders/{season}/{game_type}"
        else:
            url = f"{NHL_WEB_BASE_URL}/v1/goalie-stats-leaders/current"
        
        params = {}
        if categories:
            params["categories"] = categories
        if limit is not None:
            params["limit"] = limit
        
        return self._get(url, params=params)
    
    # ==================== Stats API Methods ====================
    
    def get_players(self, lang: str = DEFAULT_LANG, **kwargs) -> Optional[Dict]:
        """
        Get player information from stats API.
        
        Args:
            lang: Language code (default: "en")
            **kwargs: Query parameters (include, exclude, cayenneExp, sort, dir, start, limit)
        """
        url = f"{NHL_STATS_BASE_URL}/{lang}/players"
        return self._get(url, params=kwargs)
    
    def get_skater_stats(self, report: str, cayenne_exp: str, lang: str = DEFAULT_LANG,
                        **kwargs) -> Optional[Dict]:
        """
        Get skater stats for a specific report.
        
        Args:
            report: Report type (e.g., "summary")
            cayenne_exp: Cayenne expression (required, e.g., "seasonId=20232024")
            lang: Language code
            **kwargs: Additional query parameters
        """
        url = f"{NHL_STATS_BASE_URL}/{lang}/skater/{report}"
        params = {"cayenneExp": cayenne_exp, **kwargs}
        return self._get(url, params=params)
    
    def get_goalie_stats(self, report: str, cayenne_exp: str, lang: str = DEFAULT_LANG,
                        **kwargs) -> Optional[Dict]:
        """
        Get goalie stats for a specific report.
        
        Args:
            report: Report type (e.g., "summary")
            cayenne_exp: Cayenne expression (required, e.g., "seasonId=20232024")
            lang: Language code
            **kwargs: Additional query parameters
        """
        url = f"{NHL_STATS_BASE_URL}/{lang}/goalie/{report}"
        params = {"cayenneExp": cayenne_exp, **kwargs}
        return self._get(url, params=params)
    
    def get_team_stats_rest(self, report: str, lang: str = DEFAULT_LANG, **kwargs) -> Optional[Dict]:
        """
        Get team stats from stats API.
        
        Args:
            report: Report type (e.g., "summary")
            lang: Language code
            **kwargs: Query parameters (cayenneExp, sort, dir, start, limit, etc.)
        """
        url = f"{NHL_STATS_BASE_URL}/{lang}/team/{report}"
        return self._get(url, params=kwargs)
    
    def get_teams(self, lang: str = DEFAULT_LANG) -> Optional[Dict]:
        """
        Get list of all teams.
        
        Args:
            lang: Language code
        """
        url = f"{NHL_STATS_BASE_URL}/{lang}/team"
        return self._get(url)
    
    def get_team_by_id(self, team_id: int, lang: str = DEFAULT_LANG) -> Optional[Dict]:
        """
        Get team information by ID.
        
        Args:
            team_id: Team ID
            lang: Language code
        """
        url = f"{NHL_STATS_BASE_URL}/{lang}/team/id/{team_id}"
        return self._get(url)
    
    def get_skater_leaders_rest(self, attribute: str, lang: str = DEFAULT_LANG) -> Optional[Dict]:
        """
        Get skater leaders for a specific attribute.
        
        Args:
            attribute: Attribute name (e.g., "points")
            lang: Language code
        """
        url = f"{NHL_STATS_BASE_URL}/{lang}/leaders/skaters/{attribute}"
        return self._get(url)
    
    def get_goalie_leaders_rest(self, attribute: str, lang: str = DEFAULT_LANG) -> Optional[Dict]:
        """
        Get goalie leaders for a specific attribute.
        
        Args:
            attribute: Attribute name (e.g., "gaa")
            lang: Language code
        """
        url = f"{NHL_STATS_BASE_URL}/{lang}/leaders/goalies/{attribute}"
        return self._get(url)
    
    def get_seasons(self) -> Optional[Dict]:
        """Get list of all seasons."""
        url = f"{NHL_WEB_BASE_URL}/v1/season"
        return self._get(url)
    
    def get_game_meta(self, game_id: int) -> Optional[Dict]:
        """
        Get game metadata.
        
        Args:
            game_id: Game ID
        """
        url = f"{NHL_WEB_BASE_URL}/v1/meta/game/{game_id}"
        return self._get(url)


# Global client instance
_client = None


def get_client() -> NHLClient:
    """Get or create the global NHL client instance."""
    global _client
    if _client is None:
        _client = NHLClient()
    return _client


# Convenience functions using global client
def get_schedule(date_str: Optional[str] = None) -> Optional[Dict]:
    """Get schedule for a date or current schedule."""
    return get_client().get_schedule(date_str)


def get_scoreboard() -> Optional[Dict]:
    """Get current scoreboard."""
    return get_client().get_scoreboard()


def get_daily_scores(date_str: Optional[str] = None) -> Optional[Dict]:
    """Get daily scores for a date or current scores."""
    return get_client().get_daily_scores(date_str)


def get_game_boxscore(game_id: int) -> Optional[Dict]:
    """Get boxscore for a game."""
    return get_client().get_game_boxscore(game_id)


def get_game_play_by_play(game_id: int) -> Optional[Dict]:
    """Get play-by-play for a game."""
    return get_client().get_game_play_by_play(game_id)


def get_standings(date_str: Optional[str] = None) -> Optional[Dict]:
    """Get standings for a date or current standings."""
    return get_client().get_standings(date_str)


def get_team_roster(team: str, season: Optional[str] = None) -> Optional[Dict]:
    """Get team roster."""
    return get_client().get_team_roster(team, season)


def get_team_stats(team: str, season: Optional[str] = None, 
                   game_type: int = GAME_TYPE_REGULAR) -> Optional[Dict]:
    """Get team stats."""
    return get_client().get_team_stats(team, season, game_type)


def get_player_info(player_id: int) -> Optional[Dict]:
    """Get player information."""
    return get_client().get_player_info(player_id)

