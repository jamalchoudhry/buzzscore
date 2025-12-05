"""Game list filtering and formatting utilities."""

import logging
from typing import Dict, List
from datetime import datetime, timedelta, timezone
from pipeline.schedule import get_games_for_date
from ...espn_client import get_espn_team_logos
from .game_formatting import format_game_from_nhl
from .date_utils import get_today_first_puck_drop

logger = logging.getLogger(__name__)


def get_games_with_date_filtering(client, team_logos: Dict[str, str]) -> Dict:
    """
    Get NHL games with smart date filtering:
    - Shows yesterday's finished games until 1 hour before today's first puck drop
    - Shows today's games (all statuses) after that cutoff time
    """
    # Get current time (timezone-aware)
    current_time = datetime.now(timezone.utc).astimezone()
    today = datetime.now().strftime("%Y-%m-%d")
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    
    # Calculate today's first puck drop and cutoff time
    today_first_puck = get_today_first_puck_drop(client)
    cutoff_time = None
    if today_first_puck:
        # Ensure timezone-aware
        if today_first_puck.tzinfo is None:
            today_first_puck = today_first_puck.replace(tzinfo=timezone.utc)
        today_first_puck = today_first_puck.astimezone()
        cutoff_time = today_first_puck - timedelta(hours=1)
    
    # Determine which date to show
    show_yesterday = False
    if cutoff_time and current_time < cutoff_time:
        show_yesterday = True
        logger.info(f"Showing yesterday's games (current: {current_time}, cutoff: {cutoff_time})")
    elif not today_first_puck:
        # No games today, show yesterday's games until end of day
        show_yesterday = True
        logger.info(f"No games today, showing yesterday's games")
    else:
        logger.info(f"Showing today's games (current: {current_time}, cutoff: {cutoff_time})")
    
    # Fetch schedules
    target_date = yesterday if show_yesterday else today
    schedule_data = client.get_schedule(target_date)
    
    # Parse NHL API schedule data
    formatted_games = []
    if schedule_data:
        # Try different possible structures
        games = []
        if 'gameWeek' in schedule_data:
            for week in schedule_data.get('gameWeek', []):
                games.extend(week.get('games', []))
        elif 'games' in schedule_data:
            games = schedule_data['games']
        elif 'scoreboard' in schedule_data and 'games' in schedule_data['scoreboard']:
            games = schedule_data['scoreboard']['games']
        
        for game in games:
            formatted = format_game_from_nhl(game, team_logos)
            if not formatted:
                continue
            
            # Filter by date
            game_date = formatted.get('date', '')
            if game_date != target_date:
                continue
            
            # If showing yesterday, only include finished games
            if show_yesterday:
                game_status = formatted.get('status', '').upper()
                if game_status not in ['FINAL', 'OFF']:
                    logger.debug(f"Skipping non-finished game from yesterday: {formatted['id']}")
                    continue
            
            formatted_games.append(formatted)
    
    # Fallback to NST if no games found from NHL API
    if not formatted_games:
        logger.warning(f"No games from NHL API for {target_date}, falling back to NST")
        games = get_games_for_date(target_date)
        formatted_games = format_games_from_nst(games, team_logos, target_date, show_yesterday)
    
    return {
        "date": target_date,
        "games": formatted_games,
        "count": len(formatted_games),
        "showingYesterday": show_yesterday
    }


def format_games_from_nst(games: List[Dict], team_logos: Dict[str, str], target_date: str, show_yesterday: bool) -> List[Dict]:
    """Format NST fallback games."""
    formatted_games = []
    for game in games:
        game_date = game["date"][:10] if "T" in game["date"] else game["date"]
        if game_date != target_date:
            continue
        
        # If showing yesterday, only include finished games
        if show_yesterday:
            if game.get("status", "").upper() not in ["FINAL", "OFF"]:
                continue
        
        home_abbrev = game["home_team"]
        away_abbrev = game["away_team"]
        formatted_games.append({
            "id": str(game["gamePk"]),
            "season": game.get("season"),
            "homeAbbrev": home_abbrev,
            "awayAbbrev": away_abbrev,
            "homeScore": game["home_score"],
            "awayScore": game["away_score"],
            "status": game["status"],
            "date": game_date,
            "homeLogoUrl": team_logos.get(home_abbrev, ""),
            "awayLogoUrl": team_logos.get(away_abbrev, ""),
            "isLive": False
        })
    
    return formatted_games

