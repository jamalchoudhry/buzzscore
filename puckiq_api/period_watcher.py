"""
Period Watcher - Background task to monitor live games and trigger scrapes when periods end.

Monitors live games via NHL API and detects period transitions.
When a period ends, triggers NST and moneypuck scrapes.
"""

import logging
import time
from typing import Dict, Set, Optional
from datetime import datetime
from threading import Thread, Event

from .nhl_client import get_client
from .game_processor import process_game_players
from .moneypuck_scraper import scrape_game_advanced_stats

logger = logging.getLogger(__name__)

# Track game states
_game_states: Dict[int, Dict] = {}  # game_id -> last known state
_scraped_periods: Dict[int, Set[int]] = {}  # game_id -> set of scraped period numbers
_watcher_thread: Optional[Thread] = None
_watcher_running = Event()


def _get_period_number(game_data: Dict) -> int:
    """Extract period number from game data."""
    period = game_data.get('period', {})
    if isinstance(period, dict):
        return period.get('number', 0)
    return 0


def _get_game_state(game_data: Dict) -> str:
    """Get game state string."""
    client = get_client()
    return client.get_game_state(game_data)


def _is_period_complete(game_id: int, current_period: int, game_state: str) -> bool:
    """
    Check if a period has just completed.
    
    A period is complete if:
    1. We've seen a higher period number than before, OR
    2. Game state changed to INTERMISSION or FINAL
    """
    if game_id not in _game_states:
        return False
    
    last_state = _game_states[game_id]
    last_period = last_state.get('period', 0)
    last_game_state = last_state.get('gameState', '')
    
    # Period increased (new period started, previous one ended)
    if current_period > last_period and last_period > 0:
        return True
    
    # Game ended
    if game_state == 'FINAL' and last_game_state != 'FINAL':
        return True
    
    return False


def _should_scrape_period(game_id: int, period: int) -> bool:
    """Check if we should scrape this period (haven't scraped it yet)."""
    if game_id not in _scraped_periods:
        _scraped_periods[game_id] = set()
    
    scraped = _scraped_periods[game_id]
    if period in scraped:
        logger.debug(f"Period {period} already scraped for game {game_id}")
        return False
    
    return True


def _mark_period_scraped(game_id: int, period: int) -> None:
    """Mark a period as scraped."""
    if game_id not in _scraped_periods:
        _scraped_periods[game_id] = set()
    _scraped_periods[game_id].add(period)
    logger.info(f"Marked period {period} as scraped for game {game_id}")


def _scrape_period_data(game_id: int, period: int) -> None:
    """Trigger scrapes for a completed period."""
    logger.info(f"Period {period} ended for game {game_id}, triggering scrapes...")
    
    # Scrape NST data (this will get period-specific data if available)
    try:
        logger.info(f"Scraping NST data for game {game_id} (period {period})")
        process_game_players(game_id, force=False)  # Don't force, use cache if available
        logger.info(f"NST scrape completed for game {game_id}")
    except Exception as e:
        logger.error(f"Error scraping NST for game {game_id}: {e}", exc_info=True)
    
    # Scrape moneypuck data
    try:
        logger.info(f"Scraping moneypuck data for game {game_id} (period {period})")
        scrape_game_advanced_stats(game_id, force=False)  # Don't force, use cache if available
        logger.info(f"Moneypuck scrape completed for game {game_id}")
    except Exception as e:
        logger.error(f"Error scraping moneypuck for game {game_id}: {e}", exc_info=True)
    
    # Mark period as scraped
    _mark_period_scraped(game_id, period)


def _watch_games() -> None:
    """Main watcher loop - runs in background thread."""
    logger.info("Period watcher started")
    client = get_client()
    
    while _watcher_running.is_set():
        try:
            # Get current scoreboard
            scoreboard = client.get_scoreboard(use_cache=False)  # Get fresh data
            if not scoreboard:
                time.sleep(30)
                continue
            
            # Extract games
            games = []
            if 'gameWeek' in scoreboard:
                for week in scoreboard.get('gameWeek', []):
                    games.extend(week.get('games', []))
            elif 'games' in scoreboard:
                games = scoreboard['games']
            elif 'scoreboard' in scoreboard and 'games' in scoreboard['scoreboard']:
                games = scoreboard['scoreboard']['games']
            
            # Process each game
            for game in games:
                game_id = game.get('id')
                if not game_id:
                    continue
                
                # Get boxscore for detailed state
                boxscore = client.get_game_boxscore(game_id, use_cache=False)
                if not boxscore:
                    continue
                
                # Check if game is live
                if not client.is_game_live(boxscore):
                    # Game not live, skip
                    if game_id in _game_states:
                        # Clean up old state
                        del _game_states[game_id]
                    continue
                
                # Get current period and state
                current_period = _get_period_number(boxscore)
                game_state = _get_game_state(boxscore)
                
                # Update game state
                last_state = _game_states.get(game_id, {})
                _game_states[game_id] = {
                    'period': current_period,
                    'gameState': game_state,
                    'lastChecked': datetime.now().isoformat()
                }
                
                # Check if period just ended
                if _is_period_complete(game_id, current_period, game_state):
                    # Period ended, scrape data
                    period_to_scrape = last_state.get('period', current_period - 1)
                    if period_to_scrape > 0 and _should_scrape_period(game_id, period_to_scrape):
                        _scrape_period_data(game_id, period_to_scrape)
                
                # If game just ended, scrape final period
                if game_state == 'FINAL' and last_state.get('gameState') != 'FINAL':
                    if current_period > 0 and _should_scrape_period(game_id, current_period):
                        _scrape_period_data(game_id, current_period)
            
            # Sleep before next check
            time.sleep(30)  # Check every 30 seconds
            
        except Exception as e:
            logger.error(f"Error in period watcher: {e}", exc_info=True)
            time.sleep(30)  # Wait before retrying
    
    logger.info("Period watcher stopped")


def start_period_watcher() -> None:
    """Start the period watcher background thread."""
    global _watcher_thread, _watcher_running
    
    if _watcher_thread and _watcher_thread.is_alive():
        logger.warning("Period watcher already running")
        return
    
    _watcher_running.set()
    _watcher_thread = Thread(target=_watch_games, daemon=True)
    _watcher_thread.start()
    logger.info("Period watcher thread started")


def stop_period_watcher() -> None:
    """Stop the period watcher background thread."""
    global _watcher_running
    
    if not _watcher_running.is_set():
        return
    
    _watcher_running.clear()
    logger.info("Period watcher stopping...")
    
    if _watcher_thread:
        _watcher_thread.join(timeout=5)
        logger.info("Period watcher stopped")


def is_watcher_running() -> bool:
    """Check if period watcher is running."""
    return _watcher_running.is_set() and (_watcher_thread and _watcher_thread.is_alive())

