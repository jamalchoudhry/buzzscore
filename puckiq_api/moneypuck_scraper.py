"""
Moneypuck.com scraper for advanced analytics.

Scrapes game data from moneypuck.com after periods end.
Rate limited to 1 request per 5 seconds.
"""

import logging
import time
from typing import Optional, Dict, Any
from pathlib import Path
import requests
from bs4 import BeautifulSoup
import pandas as pd

logger = logging.getLogger(__name__)

# Rate limiting
_last_request_time: float = 0
MIN_REQUEST_INTERVAL = 5.0  # Minimum seconds between requests

# Cache directory
CACHE_DIR = Path("out/puckiq/moneypuck")


def _throttle_request() -> None:
    """Throttle requests to prevent rate limiting."""
    global _last_request_time
    now = time.time()
    elapsed = now - _last_request_time
    if elapsed < MIN_REQUEST_INTERVAL:
        sleep_time = MIN_REQUEST_INTERVAL - elapsed
        logger.debug(f"Throttling moneypuck request, sleeping {sleep_time:.2f}s")
        time.sleep(sleep_time)
    _last_request_time = time.time()


def _get_cache_path(game_id: int) -> Path:
    """Get cache file path for a game."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"game_{game_id}.json"


def scrape_game_advanced_stats(game_id: int, force: bool = False) -> Optional[Dict[str, Any]]:
    """
    Scrape advanced analytics from moneypuck.com for a specific game.
    
    Args:
        game_id: NHL game ID
        force: If True, ignore cache and re-scrape
    
    Returns:
        Dictionary with advanced stats or None on error
    """
    # Check cache first
    if not force:
        cache_path = _get_cache_path(game_id)
        if cache_path.exists():
            try:
                import json
                with open(cache_path, 'r') as f:
                    cached_data = json.load(f)
                    logger.info(f"Using cached moneypuck data for game {game_id}")
                    return cached_data
            except Exception as e:
                logger.warning(f"Error reading cache for game {game_id}: {e}")
    
    # Throttle request
    _throttle_request()
    
    # Construct URL
    url = f"https://moneypuck.com/g.htm?id={game_id}"
    
    try:
        logger.info(f"Scraping moneypuck data for game {game_id}")
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        # Parse HTML
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract data - structure may vary, this is a basic implementation
        # You may need to adjust based on actual moneypuck page structure
        stats = {
            "gameId": game_id,
            "url": url,
            "scrapedAt": time.time()
        }
        
        # Try to find tables with stats
        tables = soup.find_all('table')
        for table in tables:
            # Extract table data
            try:
                df = pd.read_html(str(table))[0]
                table_id = table.get('id', 'unknown')
                stats[f"table_{table_id}"] = df.to_dict('records')
            except:
                pass
        
        # Try to find JSON data in script tags
        scripts = soup.find_all('script')
        for script in scripts:
            if script.string and 'gameData' in script.string:
                # Try to extract JSON data
                try:
                    import json
                    import re
                    # Look for JSON objects in script
                    json_match = re.search(r'\{.*\}', script.string, re.DOTALL)
                    if json_match:
                        data = json.loads(json_match.group())
                        stats.update(data)
                except:
                    pass
        
        # Save to cache
        try:
            cache_path = _get_cache_path(game_id)
            import json
            with open(cache_path, 'w') as f:
                json.dump(stats, f, indent=2)
            logger.info(f"Cached moneypuck data for game {game_id}")
        except Exception as e:
            logger.warning(f"Error caching moneypuck data: {e}")
        
        return stats
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Error scraping moneypuck for game {game_id}: {e}")
        return None
    except Exception as e:
        logger.error(f"Error parsing moneypuck data for game {game_id}: {e}", exc_info=True)
        return None


def get_cached_advanced_stats(game_id: int) -> Optional[Dict[str, Any]]:
    """Get cached advanced stats if available."""
    cache_path = _get_cache_path(game_id)
    if cache_path.exists():
        try:
            import json
            with open(cache_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Error reading cache: {e}")
    return None

