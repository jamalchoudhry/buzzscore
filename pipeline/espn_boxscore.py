"""
ESPN API integration for game boxscore data, including player rosters and positions.
"""

from __future__ import annotations

import logging
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta

import pandas as pd
import requests

logger = logging.getLogger(__name__)

ESPN_BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl"

# Cache for ESPN event ID resolution and player mappings
_espn_event_cache: Dict[int, Optional[str]] = {}
_espn_mapping_cache: Dict[int, pd.DataFrame] = {}
_espn_cache_time: Dict[int, datetime] = {}
ESPN_CACHE_TTL = 600  # 10 minutes

# Team abbreviation mapping from ESPN to our format
ESPN_TEAM_MAP = {
    "ANA": "ANA", "ARI": "ARI", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY",
    "CAR": "CAR", "CHI": "CHI", "COL": "COL", "CBJ": "CBJ", "DAL": "DAL",
    "DET": "DET", "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "LAK": "LAK",
    "MIN": "MIN", "MTL": "MTL", "NSH": "NSH", "NJ": "NJD", "NJD": "NJD",
    "NYI": "NYI", "NYR": "NYR", "OTT": "OTT", "PHI": "PHI", "PIT": "PIT",
    "SJ": "SJS", "SJS": "SJS", "SEA": "SEA", "STL": "STL", "TB": "TBL",
    "TBL": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
    "WPG": "WPG", "WSH": "WSH"
}


def resolve_espn_event_id(game_id: int, game_date: Optional[str] = None) -> Optional[str]:
    """
    Resolve ESPN event ID from NST game_id by searching ESPN scoreboard.
    
    Args:
        game_id: NST game number (gamePk)
        game_date: Date in YYYY-MM-DD format. If None, searches today and yesterday.
    
    Returns:
        ESPN event ID string, or None if not found
    """
    # Check cache
    global _espn_event_cache, _espn_cache_time
    now = datetime.now()
    if game_id in _espn_event_cache:
        cache_time = _espn_cache_time.get(game_id)
        if cache_time and (now - cache_time).total_seconds() < ESPN_CACHE_TTL:
            logger.debug(f"Using cached ESPN event_id for game_id {game_id}")
            return _espn_event_cache[game_id]
    
    from pipeline.schedule import get_games_for_date
    
    # If no date provided, try today and yesterday
    dates_to_try = []
    if game_date:
        dates_to_try = [game_date]
    else:
        today = datetime.now().strftime("%Y-%m-%d")
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        dates_to_try = [today, yesterday]
    
    # Get game info from schedule to find teams
    game_info = None
    for date in dates_to_try:
        games = get_games_for_date(date)
        for game in games:
            if game.get("gamePk") == game_id:
                game_info = game
                break
        if game_info:
            break
    
    if not game_info:
        logger.warning(f"Could not find game info for game_id {game_id}")
        return None
    
    home_team = game_info.get("home_team", "")
    away_team = game_info.get("away_team", "")
    
    if not home_team or not away_team:
        logger.warning(f"Missing team info for game_id {game_id}")
        return None
    
    # Search ESPN scoreboard for matching game
    # Try the date from game_info first, then today/yesterday
    search_date = game_info.get("date", dates_to_try[0])
    if "T" in search_date:
        search_date = search_date[:10]
    
    try:
        # ESPN scoreboard endpoint
        url = f"{ESPN_BASE_URL}/scoreboard"
        params = {}
        if search_date:
            # ESPN uses dates in YYYYMMDD format
            date_parts = search_date.split("-")
            if len(date_parts) == 3:
                espn_date = f"{date_parts[0]}{date_parts[1]}{date_parts[2]}"
                params["dates"] = espn_date
        
        response = requests.get(url, params=params, timeout=5)  # Reduced timeout
        response.raise_for_status()
        data = response.json()
        
        # Search through events to find matching game
        events = data.get("events", [])
        for event in events:
            event_id = event.get("id", "")
            competitions = event.get("competitions", [])
            
            for comp in competitions:
                competitors = comp.get("competitors", [])
                if len(competitors) != 2:
                    continue
                
                # Get team abbreviations
                team1 = competitors[0].get("team", {})
                team2 = competitors[1].get("team", {})
                
                team1_abbrev = team1.get("abbreviation", "")
                team2_abbrev = team2.get("abbreviation", "")
                
                # Normalize abbreviations
                team1_abbrev = ESPN_TEAM_MAP.get(team1_abbrev, team1_abbrev)
                team2_abbrev = ESPN_TEAM_MAP.get(team2_abbrev, team2_abbrev)
                
                # Check if home/away teams match
                home_is_team1 = competitors[0].get("homeAway", "") == "home"
                if home_is_team1:
                    event_home = team1_abbrev
                    event_away = team2_abbrev
                else:
                    event_home = team2_abbrev
                    event_away = team1_abbrev
                
                # Match teams (case-insensitive)
                if (event_home.upper() == home_team.upper() and 
                    event_away.upper() == away_team.upper()):
                    logger.info(f"Found ESPN event_id {event_id} for game_id {game_id}")
                    # Cache the result
                    _espn_event_cache[game_id] = event_id
                    _espn_cache_time[game_id] = now
                    return event_id
        
        logger.warning(f"Could not find ESPN event_id for game_id {game_id} (teams: {away_team} @ {home_team})")
        return None
        
    except Exception as e:
        logger.error(f"Error resolving ESPN event_id for game_id {game_id}: {e}", exc_info=True)
        return None


def get_espn_player_team_mapping(game_id: int, game_date: Optional[str] = None) -> pd.DataFrame:
    """
    Return a DataFrame with one row per player in the game, based on ESPN boxscore.
    
    Columns:
      - player: full name (string)
      - team_full: ESPN's displayName for the team (e.g. 'Buffalo Sabres')
      - team_abbrev: ESPN team abbreviation (e.g. 'BUF')
      - position_raw: ESPN position code (e.g. 'C', 'LW', 'RW', 'D', 'G')
      - is_home: True for home team players, False for away
    
    Args:
        game_id: NST game number (gamePk)
        game_date: Date in YYYY-MM-DD format. If None, will try to infer.
    
    Returns:
        DataFrame with player mappings, or empty DataFrame on error
    """
    # Check cache
    global _espn_mapping_cache, _espn_cache_time
    now = datetime.now()
    if game_id in _espn_mapping_cache:
        cache_time = _espn_cache_time.get(game_id)
        if cache_time and (now - cache_time).total_seconds() < ESPN_CACHE_TTL:
            logger.debug(f"Using cached ESPN mapping for game_id {game_id}")
            return _espn_mapping_cache[game_id].copy()
    
    # Resolve ESPN event ID
    espn_event_id = resolve_espn_event_id(game_id, game_date)
    
    if not espn_event_id:
        logger.warning(f"Could not resolve ESPN event_id for game_id {game_id}")
        return pd.DataFrame(columns=["player", "team_full", "team_abbrev", "position_raw", "is_home"])
    
    try:
        # Fetch ESPN game summary/boxscore
        url = f"{ESPN_BASE_URL}/summary"
        params = {"event": espn_event_id}
        
        response = requests.get(url, params=params, timeout=5)  # Reduced timeout
        response.raise_for_status()
        data = response.json()
        
        players_list = []
        
        # Extract boxscore data
        boxscore = data.get("boxscore", {})
        
        # ESPN structure: boxscore.players is an array with one entry per team
        # Each entry has: team, statistics (with athletes arrays)
        team_players_data = boxscore.get("players", [])
        
        # Also try boxscore.teams as fallback
        teams = boxscore.get("teams", [])
        
        # Get home/away info from header/competitions
        home_team_abbrev = None
        away_team_abbrev = None
        event = data.get("header", {}).get("competitions", [])
        if event and len(event) > 0:
            comp = event[0]
            competitors = comp.get("competitors", [])
            for comp in competitors:
                team_info = comp.get("team", {})
                abbrev = team_info.get("abbreviation", "")
                abbrev = ESPN_TEAM_MAP.get(abbrev, abbrev)
                if comp.get("homeAway", "").lower() == "home":
                    home_team_abbrev = abbrev
                else:
                    away_team_abbrev = abbrev
        
        # Process boxscore.players structure (preferred)
        if team_players_data and len(team_players_data) >= 2:
            for team_idx, team_data in enumerate(team_players_data):
                team_info = team_data.get("team", {})
                team_display_name = team_info.get("displayName", "")
                team_abbrev = team_info.get("abbreviation", "")
                team_abbrev = ESPN_TEAM_MAP.get(team_abbrev, team_abbrev)
                
                # Determine if home team
                if home_team_abbrev:
                    is_home = (team_abbrev == home_team_abbrev)
                else:
                    # Fallback: usually second team (index 1) is home in ESPN
                    is_home = (team_idx == 1)
                
                # Get players from statistics
                statistics = team_data.get("statistics", [])
                for stat_group in statistics:
                    athletes = stat_group.get("athletes", [])
                    for athlete_entry in athletes:
                        # Extract athlete info
                        athlete = athlete_entry.get("athlete", {})
                        if not athlete:
                            athlete = athlete_entry
                        
                        player_name = athlete.get("displayName", "") or athlete.get("fullName", "") or athlete.get("name", "")
                        if not player_name:
                            continue
                        
                        # Get position
                        position_info = athlete.get("position", {})
                        if isinstance(position_info, dict):
                            position_raw = position_info.get("abbreviation", "") or position_info.get("name", "")
                        else:
                            position_raw = str(position_info) if position_info else ""
                        
                        # Normalize position codes
                        position_raw = position_raw.upper().strip()
                        if position_raw in ["L", "LEFT WING", "LEFT"]:
                            position_raw = "LW"
                        elif position_raw in ["R", "RIGHT WING", "RIGHT"]:
                            position_raw = "RW"
                        elif position_raw in ["C", "CENTER"]:
                            position_raw = "C"
                        elif position_raw in ["D", "DEFENSE", "DEFENCE", "DEFENSEMAN", "DEFENCEMAN"]:
                            position_raw = "D"
                        elif position_raw in ["G", "GOALIE", "GOALTENDER", "GOALKEEPER"]:
                            position_raw = "G"
                        elif position_raw in ["F", "FORWARD"]:
                            position_raw = "F"
                        
                        # Default to F if position is unclear
                        if not position_raw or position_raw not in ["C", "LW", "RW", "F", "D", "G"]:
                            position_raw = "F"
                        
                        players_list.append({
                            "player": player_name.strip(),
                            "team_full": team_display_name,
                            "team_abbrev": team_abbrev,
                            "position_raw": position_raw,
                            "is_home": is_home,
                            "headshot_url": headshot_url
                        })
        
        # Fallback: try boxscore.teams structure
        elif teams and len(teams) >= 2:
            for team_idx, team_data in enumerate(teams):
                team_info = team_data.get("team", {})
                if not team_info:
                    team_info = team_data
                
                team_display_name = team_info.get("displayName", "")
                team_abbrev = team_info.get("abbreviation", "")
                team_abbrev = ESPN_TEAM_MAP.get(team_abbrev, team_abbrev)
                
                is_home = team_data.get("homeAway", "").lower() == "home"
                if not is_home and team_idx == 0:
                    is_home = True
                
                # Get players from statistics
                statistics = team_data.get("statistics", [])
                for stat_group in statistics:
                    athletes = stat_group.get("athletes", [])
                    for athlete_entry in athletes:
                        athlete = athlete_entry.get("athlete", {})
                        if not athlete:
                            athlete = athlete_entry
                        
                        player_name = athlete.get("displayName", "") or athlete.get("fullName", "") or athlete.get("name", "")
                        if not player_name:
                            continue
                        
                        # Extract headshot URL
                        headshot_url = ""
                        headshot_data = athlete.get("headshot", {})
                        if isinstance(headshot_data, dict):
                            headshot_url = headshot_data.get("href", "")
                        elif isinstance(headshot_data, str):
                            headshot_url = headshot_data
                        
                        # Also check links array for headshot
                        if not headshot_url:
                            links = athlete.get("links", [])
                            for link in links:
                                if isinstance(link, dict) and "headshot" in link.get("rel", []):
                                    headshot_url = link.get("href", "")
                                    break
                        
                        position_info = athlete.get("position", {})
                        if isinstance(position_info, dict):
                            position_raw = position_info.get("abbreviation", "") or position_info.get("name", "")
                        else:
                            position_raw = str(position_info) if position_info else ""
                        
                        # Normalize position codes (same as above)
                        position_raw = position_raw.upper().strip()
                        if position_raw in ["L", "LEFT WING", "LEFT"]:
                            position_raw = "LW"
                        elif position_raw in ["R", "RIGHT WING", "RIGHT"]:
                            position_raw = "RW"
                        elif position_raw in ["C", "CENTER"]:
                            position_raw = "C"
                        elif position_raw in ["D", "DEFENSE", "DEFENCE", "DEFENSEMAN", "DEFENCEMAN"]:
                            position_raw = "D"
                        elif position_raw in ["G", "GOALIE", "GOALTENDER", "GOALKEEPER"]:
                            position_raw = "G"
                        elif position_raw in ["F", "FORWARD"]:
                            position_raw = "F"
                        
                        if not position_raw or position_raw not in ["C", "LW", "RW", "F", "D", "G"]:
                            position_raw = "F"
                        
                        players_list.append({
                            "player": player_name.strip(),
                            "team_full": team_display_name,
                            "team_abbrev": team_abbrev,
                            "position_raw": position_raw,
                            "is_home": is_home,
                            "headshot_url": headshot_url
                        })
        
        if not players_list:
            logger.warning(f"ESPN boxscore for event {espn_event_id} has no players")
            return pd.DataFrame(columns=["player", "team_full", "team_abbrev", "position_raw", "is_home"])
            
        
        if not players_list:
            logger.warning(f"No players found in ESPN boxscore for event {espn_event_id}")
            return pd.DataFrame(columns=["player", "team_full", "team_abbrev", "position_raw", "is_home"])
        
        df = pd.DataFrame(players_list)
        logger.info(f"Retrieved {len(df)} players from ESPN for game_id {game_id}")
        
        # Cache the result
        _espn_mapping_cache[game_id] = df.copy()
        _espn_cache_time[game_id] = now
        
        return df
        
    except Exception as e:
        logger.error(f"Error fetching ESPN player mapping for game_id {game_id}: {e}", exc_info=True)
        return pd.DataFrame(columns=["player", "team_full", "team_abbrev", "position_raw", "is_home"])

