"""Utilities for extracting and formatting player roster from NHL API."""

import logging
from typing import Optional, Dict, List

logger = logging.getLogger(__name__)


def extract_player_name(spot: Dict) -> Optional[str]:
    """Extract player name from roster spot, trying multiple formats."""
    # Try nested dict format
    first_name = spot.get('firstName', {})
    if isinstance(first_name, dict):
        first_name = first_name.get('default', '')
    elif isinstance(first_name, str):
        pass  # Already a string
    else:
        first_name = ''
    
    last_name = spot.get('lastName', {})
    if isinstance(last_name, dict):
        last_name = last_name.get('default', '')
    elif isinstance(last_name, str):
        pass
    else:
        last_name = ''
    
    full_name = f"{first_name} {last_name}".strip().upper()
    return full_name if full_name else None


def get_roster_spots(pbp: Dict) -> List[Dict]:
    """Extract roster spots from play-by-play data, trying multiple locations."""
    if not isinstance(pbp, dict):
        return []
    
    roster_spots = []
    
    # Try multiple possible locations
    possible_paths = [
        pbp.get('rosterSpots'),
        pbp.get('data', {}).get('rosterSpots') if isinstance(pbp.get('data'), dict) else None,
        pbp.get('gameData', {}).get('rosterSpots') if isinstance(pbp.get('gameData'), dict) else None,
    ]
    
    for spots in possible_paths:
        if isinstance(spots, list):
            roster_spots = spots
            break
    
    if not isinstance(roster_spots, list):
        logger.warning(f"rosterSpots is not a list: {type(roster_spots)}")
        return []
    
    return roster_spots


def format_roster_player(spot: Dict, home_team: Dict, away_team: Dict) -> Optional[Dict]:
    """Format a single roster spot into player dict."""
    if not isinstance(spot, dict):
        return None
    
    player_id = spot.get('playerId')
    if not player_id:
        return None
    
    # Extract name
    full_name = extract_player_name(spot)
    if not full_name:
        return None
    
    # Extract position
    position_code = spot.get('positionCode', 'F')
    if position_code not in ['C', 'LW', 'RW', 'F', 'D', 'G']:
        position_code = 'F'
    
    # Determine team
    team_id = spot.get('teamId')
    is_home = False
    team_abbrev = ''
    
    if isinstance(home_team, dict):
        home_id = home_team.get('id')
        if team_id == home_id:
            is_home = True
            team_abbrev = home_team.get('abbrev', '')
    
    if not team_abbrev and isinstance(away_team, dict):
        away_id = away_team.get('id')
        if team_id == away_id:
            team_abbrev = away_team.get('abbrev', '')
    
    return {
        "id": str(player_id),
        "name": full_name,
        "teamAbbrev": team_abbrev,
        "position": position_code,
        "rating": 0.0,  # No rating yet
        "toi": 0.0,
        "playerId": player_id,
        "headshotUrl": f"https://assets.nhle.com/mugs/nhl/{player_id}.png"
    }


def fetch_nhl_roster(game_id: int, client) -> List[Dict]:
    """Extract roster from NHL API play-by-play."""
    logger.info(f"[ROSTER] Fetching NHL roster for game {game_id}")
    
    try:
        pbp = client.get_game_play_by_play(game_id, use_cache=True)
        
        if not pbp or not isinstance(pbp, dict):
            logger.warning(f"[ROSTER] PBP is None or not a dict for game {game_id}")
            return []
        
        logger.debug(f"[ROSTER] PBP keys: {list(pbp.keys())[:10]}")
        
        # Get team info
        home_team = pbp.get('homeTeam', {})
        away_team = pbp.get('awayTeam', {})
        
        if not isinstance(home_team, dict):
            logger.warning(f"[ROSTER] homeTeam is not a dict: {type(home_team)}")
            home_team = {}
        
        if not isinstance(away_team, dict):
            logger.warning(f"[ROSTER] awayTeam is not a dict: {type(away_team)}")
            away_team = {}
        
        # Get roster spots
        roster_spots = get_roster_spots(pbp)
        logger.info(f"[ROSTER] Found {len(roster_spots)} roster spots")
        
        if not roster_spots:
            return []
        
        # Format players
        roster_players = []
        for spot in roster_spots:
            try:
                player = format_roster_player(spot, home_team, away_team)
                if player:
                    roster_players.append(player)
            except Exception as e:
                logger.warning(f"[ROSTER] Error formatting player spot: {e}")
                continue
        
        logger.info(f"[ROSTER] Successfully formatted {len(roster_players)} players")
        return roster_players
        
    except Exception as e:
        logger.error(f"[ROSTER] Error fetching roster for game {game_id}: {e}", exc_info=True)
        return []


def get_roster_dict(pbp: Dict) -> Dict[str, int]:
    """Create player name -> playerId mapping."""
    roster_dict = {}
    
    if not isinstance(pbp, dict):
        return roster_dict
    
    roster_spots = get_roster_spots(pbp)
    
    for spot in roster_spots:
        if not isinstance(spot, dict):
            continue
        
        player_id = spot.get('playerId')
        if not player_id:
            continue
        
        full_name = extract_player_name(spot)
        if full_name:
            roster_dict[full_name] = player_id
    
    return roster_dict

