"""Game endpoints - thin wrappers around helper functions."""

import logging
from typing import Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Query

from pipeline.schedule import get_games_for_date
from ..espn_client import get_espn_team_logos
from ..nhl_client import get_client
from ..moneypuck_scraper import scrape_game_advanced_stats, get_cached_advanced_stats
from .helpers import (
    get_games_with_date_filtering,
    get_players_for_game,
    get_debug_data_for_game,
    get_raw_players_for_game,
    get_player_stats_aggregated,
    extract_game_events,
    extract_game_goals,
    format_game_from_nhl,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/games")
async def get_games(
    date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format. Defaults to today only.")
):
    """
    Get NHL games with smart date filtering:
    - Shows yesterday's finished games until 1 hour before today's first puck drop
    - Shows today's games (all statuses) after that cutoff time
    """
    try:
        client = get_client()
        team_logos = get_espn_team_logos()
        return get_games_with_date_filtering(client, team_logos)
    except Exception as e:
        logger.error(f"Error fetching games: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching games: {str(e)}")


@router.get("/games/yesterday")
async def get_yesterday_games():
    """Get yesterday's NHL games."""
    try:
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        logger.info(f"Request for yesterday's games ({yesterday})")
        
        games = get_games_for_date(yesterday)
        team_logos = get_espn_team_logos()
        
        formatted_games = []
        for game in games:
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
                "date": game["date"][:10] if "T" in game["date"] else game["date"],
                "homeLogoUrl": team_logos.get(home_abbrev, ""),
                "awayLogoUrl": team_logos.get(away_abbrev, "")
            })
        
        return {
            "date": yesterday,
            "games": formatted_games,
            "count": len(formatted_games)
        }
    except Exception as e:
        logger.error(f"Error fetching yesterday's games: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching games: {str(e)}")


@router.get("/games/{game_id}/players")
async def get_game_players(
    game_id: int,
    season: Optional[str] = Query(None, description="Season in format YYYYMM (e.g., 20252026). Auto-detected if not provided.")
):
    """Get player ratings for a specific game from NST. Returns available data for live games (may be partial)."""
    try:
        client = get_client()
        return get_players_for_game(game_id, season, client)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching players: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching players: {str(e)}")


@router.get("/games/{game_id}/players/debug")
async def get_game_players_debug(game_id: int):
    """Debug endpoint to inspect NHL API structure for a game."""
    try:
        client = get_client()
        return get_debug_data_for_game(game_id, client)
    except Exception as e:
        logger.error(f"[DEBUG] Error in debug endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Debug error: {str(e)}")


@router.get("/games/{game_id}/players/raw")
async def get_game_players_raw(
    game_id: int,
    season: Optional[str] = Query(None, description="Season in format YYYYMM (e.g., 20252026). Auto-detected if not provided."),
    sort_by: Optional[str] = Query("team", description="Sort by: 'team', 'position', 'rating', 'name'"),
    team_filter: Optional[str] = Query(None, description="Filter by team abbreviation (e.g., BUF, CAR)"),
    force: bool = Query(False, description="Force re-scrape from NST (ignores caches)")
):
    """Get raw scraped player data for a specific game with all available columns. Useful for debugging."""
    try:
        return get_raw_players_for_game(game_id, season, sort_by or "team", team_filter, force)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching raw player data for game {game_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching raw player data: {str(e)}")


@router.get("/games/live")
async def get_live_games():
    """Get only live games currently in progress."""
    try:
        client = get_client()
        team_logos = get_espn_team_logos()
        
        # Get current scoreboard
        scoreboard = client.get_scoreboard()
        if not scoreboard:
            return {"games": [], "count": 0}
        
        # Extract games
        games = []
        if 'gameWeek' in scoreboard:
            for week in scoreboard.get('gameWeek', []):
                games.extend(week.get('games', []))
        elif 'games' in scoreboard:
            games = scoreboard['games']
        elif 'scoreboard' in scoreboard and 'games' in scoreboard['scoreboard']:
            games = scoreboard['scoreboard']['games']
        
        # Filter for live games only
        live_games = []
        for game in games:
            if client.is_game_live(game):
                formatted = format_game_from_nhl(game, team_logos)
                if formatted:
                    live_games.append(formatted)
        
        return {
            "games": live_games,
            "count": len(live_games)
        }
    except Exception as e:
        logger.error(f"Error fetching live games: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching live games: {str(e)}")


@router.get("/games/{game_id}/live")
async def get_game_live(game_id: int):
    """Get live game data including boxscore and play-by-play."""
    try:
        client = get_client()
        
        # Get boxscore
        boxscore = client.get_game_boxscore(game_id, use_cache=False)
        if not boxscore:
            raise HTTPException(status_code=404, detail=f"Game {game_id} not found")
        
        # Get play-by-play
        pbp = client.get_game_play_by_play(game_id, use_cache=False)
        
        # Extract key info
        home_team = boxscore.get('homeTeam', {})
        away_team = boxscore.get('awayTeam', {})
        period = boxscore.get('period', {})
        
        home_abbrev = home_team.get('abbrev', '')
        away_abbrev = away_team.get('abbrev', '')
        
        return {
            "gameId": str(game_id),
            "homeAbbrev": home_abbrev,
            "awayAbbrev": away_abbrev,
            "homeScore": home_team.get('score', 0),
            "awayScore": away_team.get('score', 0),
            "homeTeam": {
                "abbrev": home_abbrev,
                "name": home_team.get('name', ''),
                "score": home_team.get('score', 0)
            },
            "awayTeam": {
                "abbrev": away_abbrev,
                "name": away_team.get('name', ''),
                "score": away_team.get('score', 0)
            },
            "gameState": client.get_game_state(boxscore),
            "isLive": client.is_game_live(boxscore),
            "period": period.get('number', 0) if isinstance(period, dict) else 0,
            "periodType": period.get('type', '') if isinstance(period, dict) else '',
            "timeRemaining": period.get('timeRemaining', '') if isinstance(period, dict) else '',
            "boxscore": boxscore,
            "playByPlay": pbp
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching live game data for {game_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching live game data: {str(e)}")


@router.get("/games/{game_id}/events")
async def get_game_events(
    game_id: int,
    event_type: Optional[str] = Query(None, description="Filter by event type (e.g., 'goal', 'shot')"),
    period: Optional[int] = Query(None, description="Filter by period number"),
    team: Optional[str] = Query(None, description="Filter by team abbreviation (e.g., 'TOR')")
):
    """
    Get all events with coordinates for a specific game.
    Returns events that can be plotted on an event map.
    
    Coordinate system:
    - NHL rink dimensions: 200ft × 85ft
    - Center is [0, 0]
    - X-axis: length of rink (negative to positive)
    - Y-axis: width of rink (negative to positive)
    - Values are in feet
    """
    try:
        client = get_client()
        pbp = client.get_game_play_by_play(game_id, use_cache=True)
        
        if not pbp:
            raise HTTPException(status_code=404, detail=f"Play-by-play not found for game {game_id}")
        
        return extract_game_events(pbp, event_type, period, team)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching events for game {game_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching events: {str(e)}")


@router.get("/games/{game_id}/goals")
async def get_game_goals(game_id: int):
    """Get goal events for a specific game from play-by-play."""
    try:
        client = get_client()
        pbp = client.get_game_play_by_play(game_id, use_cache=False)
        
        if not pbp:
            raise HTTPException(status_code=404, detail=f"Play-by-play not found for game {game_id}")
        
        return extract_game_goals(pbp)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching goals for game {game_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching goals: {str(e)}")


@router.get("/games/{game_id}/advanced-stats")
async def get_game_advanced_stats(
    game_id: int,
    force: bool = Query(False, description="Force re-scrape from moneypuck")
):
    """Get advanced analytics from moneypuck.com for a specific game."""
    try:
        # Try cache first
        if not force:
            cached = get_cached_advanced_stats(game_id)
            if cached:
                logger.info(f"Returning cached advanced stats for game {game_id}")
                return cached
        
        # Scrape if not cached or forced
        stats = scrape_game_advanced_stats(game_id, force=force)
        if not stats:
            raise HTTPException(
                status_code=404,
                detail=f"Advanced stats not available for game {game_id}"
            )
        
        return stats
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching advanced stats for game {game_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching advanced stats: {str(e)}")


@router.get("/games/{game_id}/players/{player_id}/stats")
async def get_player_stats(
    game_id: int,
    player_id: int
):
    """Get comprehensive player stats from NHL API, NST, and Moneypuck."""
    try:
        client = get_client()
        return get_player_stats_aggregated(game_id, player_id, client)
    except Exception as e:
        logger.error(f"Error fetching player stats for {player_id} in game {game_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching player stats: {str(e)}")


@router.get("/games/{game_id}/players/{player_id}/stats/debug")
async def get_player_stats_debug(
    game_id: int,
    player_id: int
):
    """Debug endpoint to inspect player stats extraction process."""
    from pathlib import Path
    from ..config import OUT_DIR
    from ..game_processor import get_raw_csv_path, get_players_csv_path
    from ..moneypuck_scraper import get_cached_advanced_stats
    from ..moneypuck_scraper import CACHE_DIR
    
    try:
        client = get_client()
        result = {
            "gameId": game_id,
            "playerId": player_id,
            "nst": {},
            "moneypuck": {},
            "nhl": {},
            "playerInfo": {}
        }
        
        # Check NST files
        raw_csv_path = get_raw_csv_path(game_id)
        players_csv_path = get_players_csv_path(game_id)
        result["nst"] = {
            "rawCsvExists": raw_csv_path.exists(),
            "rawCsvPath": str(raw_csv_path),
            "playersCsvExists": players_csv_path.exists(),
            "playersCsvPath": str(players_csv_path)
        }
        
        # Try to load NST data and get sample names
        try:
            from ..game_processor import process_game_players
            processed_df = process_game_players(game_id, season=None, force=False)
            if not processed_df.empty:
                result["nst"]["dataExists"] = True
                result["nst"]["rowCount"] = len(processed_df)
                result["nst"]["columns"] = list(processed_df.columns)[:20]
                # Get sample player names
                name_cols = [col for col in ['player', '_player_name', 'Player', 'PLAYER', 'name', 'Name'] if col in processed_df.columns]
                if name_cols:
                    sample_names = [str(row.get(name_cols[0], "")) for _, row in processed_df.head(10).iterrows()]
                    result["nst"]["samplePlayerNames"] = sample_names
                    result["nst"]["nameColumn"] = name_cols[0]
            else:
                result["nst"]["dataExists"] = False
                result["nst"]["message"] = "DataFrame is empty"
        except ValueError as e:
            result["nst"]["dataExists"] = False
            result["nst"]["error"] = str(e)
        except Exception as e:
            result["nst"]["dataExists"] = False
            result["nst"]["error"] = str(e)
            result["nst"]["errorType"] = type(e).__name__
        
        # Check Moneypuck cache
        moneypuck_cache_path = CACHE_DIR / f"game_{game_id}.json"
        result["moneypuck"] = {
            "cacheExists": moneypuck_cache_path.exists(),
            "cachePath": str(moneypuck_cache_path)
        }
        
        moneypuck_data = get_cached_advanced_stats(game_id)
        if moneypuck_data:
            result["moneypuck"]["dataExists"] = True
            result["moneypuck"]["keys"] = list(moneypuck_data.keys())[:20]
            # Try to find sample player names
            sample_names = []
            for key, value in list(moneypuck_data.items())[:5]:
                if isinstance(value, list) and len(value) > 0:
                    if isinstance(value[0], dict):
                        for row in value[:5]:
                            for name_field in ['Player', 'player', 'name', 'Name']:
                                if name_field in row:
                                    sample_names.append(str(row.get(name_field, "")))
                                    break
                            if len(sample_names) >= 5:
                                break
                        if sample_names:
                            result["moneypuck"]["samplePlayerNames"] = sample_names
                            result["moneypuck"]["sampleTableKey"] = key
                            break
        else:
            result["moneypuck"]["dataExists"] = False
        
        # Check NHL API data
        boxscore = client.get_game_boxscore(game_id, use_cache=True)
        pbp = client.get_game_play_by_play(game_id, use_cache=True)
        
        result["nhl"] = {
            "boxscoreExists": boxscore is not None,
            "pbpExists": pbp is not None
        }
        
        if boxscore:
            result["nhl"]["boxscoreKeys"] = list(boxscore.keys())[:20]
            if 'playerByGameStats' in boxscore:
                pbg_stats = boxscore['playerByGameStats']
                result["nhl"]["playerByGameStatsType"] = type(pbg_stats).__name__
                if isinstance(pbg_stats, dict):
                    result["nhl"]["playerByGameStatsKeys"] = list(pbg_stats.keys())[:10]
                    # Check if player is in there
                    if player_id in pbg_stats or str(player_id) in pbg_stats:
                        result["nhl"]["playerFoundInStats"] = True
                    else:
                        result["nhl"]["playerFoundInStats"] = False
                elif isinstance(pbg_stats, list):
                    result["nhl"]["playerByGameStatsCount"] = len(pbg_stats)
                    # Check if player is in list
                    player_found = any(p.get('playerId') == player_id for p in pbg_stats if isinstance(p, dict))
                    result["nhl"]["playerFoundInStats"] = player_found
        
        # Get player name from roster
        player_name = "UNKNOWN"
        if pbp:
            roster_spots = pbp.get('rosterSpots', [])
            for spot in roster_spots:
                if spot.get('playerId') == player_id:
                    first_name = spot.get('firstName', {}).get('default', '') if isinstance(spot.get('firstName'), dict) else ''
                    last_name = spot.get('lastName', {}).get('default', '') if isinstance(spot.get('lastName'), dict) else ''
                    player_name = f"{first_name} {last_name}".strip().upper()
                    break
        
        result["playerInfo"] = {
            "playerName": player_name,
            "playerId": player_id
        }
        
        # Try to extract stats
        from .helpers.stats_extraction import extract_nhl_player_stats, extract_nst_player_stats, extract_moneypuck_player_stats
        from ..game_processor import process_game_players
        
        nhl_stats = extract_nhl_player_stats(boxscore, player_id) if boxscore else None
        result["nhl"]["statsExtracted"] = nhl_stats is not None
        if nhl_stats:
            result["nhl"]["statsKeys"] = list(nhl_stats.keys())[:10]
        
        try:
            processed_df = process_game_players(game_id, season=None, force=False)
            if not processed_df.empty:
                nst_stats = extract_nst_player_stats(processed_df, player_name)
                result["nst"]["statsExtracted"] = nst_stats is not None
                if nst_stats:
                    result["nst"]["statsKeys"] = list(nst_stats.keys())[:10]
        except Exception as e:
            result["nst"]["statsExtracted"] = False
            result["nst"]["extractionError"] = str(e)
        
        if moneypuck_data:
            mp_stats = extract_moneypuck_player_stats(moneypuck_data, player_name)
            result["moneypuck"]["statsExtracted"] = mp_stats is not None
            if mp_stats:
                result["moneypuck"]["statsKeys"] = list(mp_stats.keys())[:10]
        
        return result
        
    except Exception as e:
        logger.error(f"Error in debug endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Debug error: {str(e)}")
