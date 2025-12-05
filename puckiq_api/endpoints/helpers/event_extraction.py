"""Event extraction from play-by-play data."""

import logging
from typing import Optional, Dict

logger = logging.getLogger(__name__)


def extract_game_events(pbp: Dict, event_type: Optional[str], period: Optional[int], team: Optional[str]) -> Dict:
    """
    Extract all events with coordinates for a specific game.
    Returns events that can be plotted on an event map.
    
    Coordinate system:
    - NHL rink dimensions: 200ft × 85ft
    - Center is [0, 0]
    - X-axis: length of rink (negative to positive)
    - Y-axis: width of rink (negative to positive)
    - Values are in feet
    """
    if not pbp:
        return {
            "gameId": None,
            "events": [],
            "totalEvents": 0,
            "coordinateSystem": {
                "rinkDimensions": {"length": 200, "width": 85, "unit": "feet"},
                "center": [0, 0],
                "xAxis": "length of rink (negative to positive)",
                "yAxis": "width of rink (negative to positive)"
            }
        }
    
    # Get roster for player name lookup
    roster_spots = pbp.get('rosterSpots', [])
    roster_dict = {}
    for spot in roster_spots:
        player_id = spot.get('playerId')
        if player_id:
            first_name = spot.get('firstName', {}).get('default', '') if isinstance(spot.get('firstName'), dict) else ''
            last_name = spot.get('lastName', {}).get('default', '') if isinstance(spot.get('lastName'), dict) else ''
            full_name = f"{first_name} {last_name}".strip()
            if full_name:
                roster_dict[player_id] = full_name
    
    # Get team info for team abbreviation lookup
    home_team = pbp.get('homeTeam', {})
    away_team = pbp.get('awayTeam', {})
    home_abbrev = home_team.get('abbrev', '') if isinstance(home_team, dict) else ''
    away_abbrev = away_team.get('abbrev', '') if isinstance(away_team, dict) else ''
    
    # Extract events with coordinates
    events = []
    plays = pbp.get('plays', [])
    
    for play in plays:
        details = play.get('details', {})
        if not isinstance(details, dict):
            continue
        
        # Only include events with coordinates
        x_coord = details.get('xCoord')
        y_coord = details.get('yCoord')
        if x_coord is None or y_coord is None:
            continue
        
        # Get event type
        type_desc = play.get('typeDescKey', '').lower()
        
        # Apply filters
        if event_type and type_desc != event_type.lower():
            continue
        
        # Get period
        period_desc = play.get('periodDescriptor', {})
        period_num = period_desc.get('number', 0) if isinstance(period_desc, dict) else 0
        if period and period_num != period:
            continue
        
        # Get team
        event_owner_team_id = details.get('eventOwnerTeamId')
        team_abbrev = ''
        if isinstance(event_owner_team_id, dict):
            team_abbrev = event_owner_team_id.get('abbrev', '')
        elif isinstance(event_owner_team_id, (int, str)):
            if isinstance(home_team, dict) and home_team.get('id') == event_owner_team_id:
                team_abbrev = home_abbrev
            elif isinstance(away_team, dict) and away_team.get('id') == event_owner_team_id:
                team_abbrev = away_abbrev
        
        if team and team_abbrev.upper() != team.upper():
            continue
        
        # Extract player info
        player_name = ''
        player_id = None
        if 'scoringPlayerId' in details:
            player_id = details.get('scoringPlayerId')
        elif 'playerId' in details:
            player_id = details.get('playerId')
        
        if player_id and player_id in roster_dict:
            player_name = roster_dict[player_id]
        
        # Build event description
        description = type_desc.replace('-', ' ').title()
        if player_name:
            description = f"{player_name} - {description}"
        
        # Extract time
        time_in_period = play.get('timeInPeriod', '')
        time_remaining = play.get('timeRemaining', '')
        
        events.append({
            "eventId": play.get('eventId'),
            "type": type_desc,
            "typeDescKey": play.get('typeDescKey', ''),
            "period": period_num,
            "timeInPeriod": time_in_period,
            "timeRemaining": time_remaining,
            "xCoord": x_coord,
            "yCoord": y_coord,
            "zoneCode": details.get('zoneCode', ''),
            "team": team_abbrev,
            "playerName": player_name,
            "playerId": player_id,
            "description": description
        })
    
    return {
        "gameId": pbp.get('id') if isinstance(pbp, dict) else None,
        "events": events,
        "totalEvents": len(events),
        "coordinateSystem": {
            "rinkDimensions": {"length": 200, "width": 85, "unit": "feet"},
            "center": [0, 0],
            "xAxis": "length of rink (negative to positive)",
            "yAxis": "width of rink (negative to positive)"
        }
    }


def extract_game_goals(pbp: Dict) -> Dict:
    """Extract goal events from play-by-play data."""
    if not pbp:
        return {
            "gameId": None,
            "goals": [],
            "count": 0
        }
    
    # Get roster for player name lookup
    roster_spots = pbp.get('rosterSpots', [])
    roster_dict = {}
    for spot in roster_spots:
        player_id = spot.get('playerId')
        if player_id:
            first_name = spot.get('firstName', {}).get('default', '') if isinstance(spot.get('firstName'), dict) else ''
            last_name = spot.get('lastName', {}).get('default', '') if isinstance(spot.get('lastName'), dict) else ''
            full_name = f"{first_name} {last_name}".strip()
            if full_name:
                roster_dict[player_id] = full_name
    
    # Extract goals from play-by-play - only exact "goal" typeDescKey (not "shot-on-goal")
    goals = []
    plays = pbp.get('plays', [])
    
    for play in plays:
        event_type = play.get('typeDescKey', '')
        # Only match exact "goal" - not "shot-on-goal" or other variations
        if event_type != 'goal':
            continue
        
        # Extract goal info
        period_desc = play.get('periodDescriptor', {})
        period_num = period_desc.get('number', 0) if isinstance(period_desc, dict) else 0
        time_remaining = play.get('timeRemaining', '') or play.get('timeInPeriod', '')
        
        # Extract team and player info from details
        details = play.get('details', {})
        if not isinstance(details, dict):
            continue
        
        # Get team abbreviation
        event_owner_team_id = details.get('eventOwnerTeamId')
        team_abbrev = ''
        if isinstance(event_owner_team_id, dict):
            team_abbrev = event_owner_team_id.get('abbrev', '')
        elif isinstance(event_owner_team_id, (int, str)):
            # Try to get from home/away team info
            home_team = pbp.get('homeTeam', {})
            away_team = pbp.get('awayTeam', {})
            if isinstance(home_team, dict) and home_team.get('id') == event_owner_team_id:
                team_abbrev = home_team.get('abbrev', '')
            elif isinstance(away_team, dict) and away_team.get('id') == event_owner_team_id:
                team_abbrev = away_team.get('abbrev', '')
        
        # Extract scorer and assists from player IDs
        scoring_player_id = details.get('scoringPlayerId')
        assist1_player_id = details.get('assist1PlayerId')
        assist2_player_id = details.get('assist2PlayerId')
        
        scorer = None
        if scoring_player_id and scoring_player_id in roster_dict:
            scorer = roster_dict[scoring_player_id]
        
        assists = []
        if assist1_player_id and assist1_player_id in roster_dict:
            assists.append(roster_dict[assist1_player_id])
        if assist2_player_id and assist2_player_id in roster_dict:
            assists.append(roster_dict[assist2_player_id])
        
        # Only add if we have a scorer (valid goal)
        if scorer:
            goals.append({
                "period": period_num,
                "timeRemaining": time_remaining,
                "team": team_abbrev,
                "scorer": scorer,
                "assists": assists,
                "goalNumber": len(goals) + 1
            })
    
    return {
        "gameId": str(pbp.get('id', '')) if isinstance(pbp, dict) else '',
        "goals": goals,
        "count": len(goals)
    }

