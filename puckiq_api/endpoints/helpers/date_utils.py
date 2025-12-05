"""Date and time utility functions."""

import logging
from typing import Optional
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)


def get_today_first_puck_drop(client) -> Optional[datetime]:
    """Get the earliest puck drop time for today's games."""
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        today_schedule = client.get_schedule(today)
        
        if not today_schedule:
            return None
        
        # Extract games from schedule
        games = []
        if 'gameWeek' in today_schedule:
            for week in today_schedule.get('gameWeek', []):
                games.extend(week.get('games', []))
        elif 'games' in today_schedule:
            games = today_schedule['games']
        elif 'scoreboard' in today_schedule and 'games' in today_schedule['scoreboard']:
            games = today_schedule['scoreboard']['games']
        
        if not games:
            return None
        
        # Find earliest start time
        earliest_time = None
        for game in games:
            start_time_utc = game.get('startTimeUTC', '')
            if not start_time_utc:
                continue
            
            try:
                dt_str = start_time_utc.replace('Z', '+00:00')
                if '+' not in dt_str and dt_str.count(':') >= 2:
                    dt_str = dt_str + '+00:00'
                dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
                
                # Ensure timezone-aware
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                
                if earliest_time is None or dt < earliest_time:
                    earliest_time = dt
            except Exception:
                continue
        
        return earliest_time
    except Exception as e:
        logger.warning(f"Error getting today's first puck drop: {e}")
        return None


def get_tomorrow_first_puck_drop(client) -> Optional[datetime]:
    """Get the earliest puck drop time for tomorrow's games."""
    try:
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        tomorrow_schedule = client.get_schedule(tomorrow)
        
        if not tomorrow_schedule:
            return None
        
        # Extract games from schedule
        games = []
        if 'gameWeek' in tomorrow_schedule:
            for week in tomorrow_schedule.get('gameWeek', []):
                games.extend(week.get('games', []))
        elif 'games' in tomorrow_schedule:
            games = tomorrow_schedule['games']
        elif 'scoreboard' in tomorrow_schedule and 'games' in tomorrow_schedule['scoreboard']:
            games = tomorrow_schedule['scoreboard']['games']
        
        if not games:
            return None
        
        # Find earliest start time
        earliest_time = None
        for game in games:
            start_time_utc = game.get('startTimeUTC', '')
            if not start_time_utc:
                continue
            
            try:
                dt_str = start_time_utc.replace('Z', '+00:00')
                if '+' not in dt_str and dt_str.count(':') >= 2:
                    dt_str = dt_str + '+00:00'
                dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
                
                # Ensure timezone-aware
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                
                if earliest_time is None or dt < earliest_time:
                    earliest_time = dt
            except Exception:
                continue
        
        return earliest_time
    except Exception as e:
        logger.warning(f"Error getting tomorrow's first puck drop: {e}")
        return None

