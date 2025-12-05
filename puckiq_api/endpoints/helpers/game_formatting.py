"""Game data formatting utilities."""

import logging
from typing import Optional, Dict
from datetime import datetime, timezone
from ...nhl_client import get_client

logger = logging.getLogger(__name__)


def format_start_time(start_time_utc: str) -> Optional[str]:
    """Format UTC start time to local time (HH:MM AM/PM format)."""
    if not start_time_utc:
        return None
    
    try:
        # Parse UTC time
        if 'T' in start_time_utc:
            # Format: "2025-11-24T23:00:00Z" or "2025-11-24T23:00:00"
            dt_str = start_time_utc.replace('Z', '+00:00')
            if '+' not in dt_str and '-' not in dt_str[-6:] and dt_str.count(':') >= 2:
                # Add timezone if missing (assume UTC)
                dt_str = dt_str + '+00:00'
            
            # Parse with timezone
            if dt_str.endswith('+00:00') or dt_str.endswith('Z'):
                dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
            else:
                dt = datetime.fromisoformat(dt_str)
            
            # Ensure timezone-aware
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            
            # Convert to local time (server timezone)
            local_dt = dt.astimezone()
            
            # Format as "7:00 PM" (remove leading zero on hour)
            formatted = local_dt.strftime("%I:%M %p").lstrip('0')
            if formatted.startswith(':'):
                formatted = '12' + formatted  # Handle midnight/noon edge case
            return formatted
    except Exception as e:
        logger.warning(f"Error formatting start time {start_time_utc}: {e}")
    
    return None


def format_game_from_nhl(game_data: Dict, team_logos: Dict[str, str]) -> Optional[Dict]:
    """Format NHL API game data to our standard format."""
    try:
        # Extract game ID
        game_id = str(game_data.get('id', ''))
        if not game_id:
            return None
        
        # Extract teams
        home_team = game_data.get('homeTeam', {})
        away_team = game_data.get('awayTeam', {})
        
        home_abbrev = home_team.get('abbrev', '')
        away_abbrev = away_team.get('abbrev', '')
        
        # Extract scores
        home_score = game_data.get('homeTeam', {}).get('score', 0)
        away_score = game_data.get('awayTeam', {}).get('score', 0)
        
        # Extract game state
        game_state = get_client().get_game_state(game_data)
        is_live = get_client().is_game_live(game_data)
        
        # Extract period info
        period = game_data.get('period', {})
        period_num = period.get('number', 0) if isinstance(period, dict) else 0
        period_type = period.get('type', '') if isinstance(period, dict) else ''
        time_remaining = period.get('timeRemaining', '') if isinstance(period, dict) else ''
        
        # Extract date and start time
        start_time_utc = game_data.get('startTimeUTC', '')
        
        # Extract date - convert UTC to local time first to get correct date
        game_date = today = datetime.now().strftime("%Y-%m-%d")  # Default to today
        if start_time_utc and 'T' in start_time_utc:
            try:
                # Parse UTC time and convert to local to get correct date
                dt_str = start_time_utc.replace('Z', '+00:00')
                if '+' not in dt_str and '-' not in dt_str[-6:] and dt_str.count(':') >= 2:
                    dt_str = dt_str + '+00:00'
                
                if dt_str.endswith('+00:00') or start_time_utc.endswith('Z'):
                    dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
                else:
                    dt = datetime.fromisoformat(dt_str)
                
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                
                # Convert to local time and extract date
                local_dt = dt.astimezone()
                game_date = local_dt.strftime("%Y-%m-%d")
            except Exception as e:
                logger.warning(f"Error parsing date from {start_time_utc}: {e}")
                # Fallback to UTC date
                game_date = start_time_utc[:10] if 'T' in start_time_utc else today
        
        # Format start time for display
        start_time = None
        if start_time_utc and not is_live and game_state not in ['FINAL', 'FINAL']:
            start_time = format_start_time(start_time_utc)
        
        result = {
            "id": game_id,
            "homeAbbrev": home_abbrev,
            "awayAbbrev": away_abbrev,
            "homeScore": home_score,
            "awayScore": away_score,
            "status": game_state,
            "isLive": is_live,
            "date": game_date,
            "homeLogoUrl": team_logos.get(home_abbrev, ""),
            "awayLogoUrl": team_logos.get(away_abbrev, ""),
            "period": period_num,
            "periodType": period_type,
            "timeRemaining": time_remaining
        }
        
        if start_time:
            result["startTime"] = start_time
        
        return result
    except Exception as e:
        logger.warning(f"Error formatting game data: {e}")
        return None

