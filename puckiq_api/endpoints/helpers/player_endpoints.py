"""Player endpoint business logic."""

import logging
from typing import Optional, Dict
from datetime import datetime, timedelta
import pandas as pd
from fastapi import HTTPException

from ...game_processor import process_game_players, get_raw_csv_path, get_players_csv_path
from ...moneypuck_scraper import get_cached_advanced_stats
from .player_roster import fetch_nhl_roster, get_roster_dict
from .player_processing import format_player_from_nst, get_team_abbrevs_from_df
from .error_handling import validate_pbp_structure, validate_boxscore_structure
from .stats_extraction import extract_nhl_player_stats, extract_nst_player_stats, extract_moneypuck_player_stats, create_stats_summary
from pipeline.schedule import get_games_for_date

logger = logging.getLogger(__name__)


def get_players_for_game(game_id: int, season: Optional[str], client) -> Dict:
    """Get player ratings for a specific game from NST. Returns available data for live games (may be partial)."""
    logger.info(f"[PLAYERS] Starting request for game {game_id} (season: {season})")
    
    # Check if game is live
    logger.debug(f"[PLAYERS] Fetching boxscore for game {game_id}")
    boxscore = None
    is_live = False
    try:
        boxscore = client.get_game_boxscore(game_id, use_cache=True)
        if validate_boxscore_structure(boxscore):
            is_live = client.is_game_live(boxscore)
            logger.debug(f"[PLAYERS] Boxscore type: {type(boxscore)}, is_live: {is_live}")
        else:
            logger.warning(f"[PLAYERS] Invalid boxscore structure for game {game_id}")
    except Exception as e:
        logger.warning(f"[PLAYERS] Error fetching boxscore: {e}")
    
    # Try to get player data from NST
    processed_df = None
    nst_error = None
    try:
        logger.debug(f"[PLAYERS] Attempting to process NST data for game {game_id}")
        processed_df = process_game_players(game_id, season=season, force=False)
        logger.debug(f"[PLAYERS] NST data processed: {len(processed_df)} rows")
    except ValueError as e:
        # This is expected for live games without NST data
        error_msg = str(e)
        if "No player data found" in error_msg:
            logger.info(f"[PLAYERS] No NST data found for game {game_id} (expected for live games)")
            nst_error = e
            processed_df = pd.DataFrame()  # Empty DataFrame
        else:
            raise
    except Exception as e:
        logger.error(f"[PLAYERS] Unexpected error processing NST data: {e}", exc_info=True)
        raise
    
    # For live or scheduled games, fetch roster from NHL API if NST data unavailable
    if processed_df is None or processed_df.empty:
        # Check game state - include live, scheduled, and preview games
        game_state = None
        if boxscore:
            game_state = boxscore.get('gameState', '')
        
        is_scheduled_or_live = (
            is_live or 
            game_state in ['PREVIEW', 'CRIT', 'LIVE', 'CRITICAL'] or
            (game_state and 'PREVIEW' in game_state.upper())
        )
        
        if is_scheduled_or_live:
            logger.info(f"[PLAYERS] Game {game_id} is live/scheduled (state: {game_state}, is_live: {is_live}) but no NST data available, fetching roster from NHL API")
            
            # Get roster from NHL API
            try:
                roster_players = fetch_nhl_roster(game_id, client)
                
                # Get team abbreviations from PBP
                pbp = client.get_game_play_by_play(game_id, use_cache=True)
                home_team_abbrev = ""
                away_team_abbrev = ""
                
                if validate_pbp_structure(pbp):
                    home_team_obj = pbp.get('homeTeam', {})
                    away_team_obj = pbp.get('awayTeam', {})
                    
                    if isinstance(home_team_obj, dict):
                        home_team_abbrev = home_team_obj.get('abbrev', '')
                    if isinstance(away_team_obj, dict):
                        away_team_abbrev = away_team_obj.get('abbrev', '')
                
                if roster_players:
                    logger.info(f"[PLAYERS] Returning {len(roster_players)} players from NHL roster")
                    return {
                        "gameId": str(game_id),
                        "homeTeam": home_team_abbrev,
                        "awayTeam": away_team_abbrev,
                        "players": roster_players,
                        "count": len(roster_players),
                        "isLive": True,
                        "hasRatings": False,
                        "message": "Roster loaded from NHL API. Ratings will appear after periods end."
                    }
                else:
                    logger.warning(f"[PLAYERS] No roster players found for game {game_id}")
                    return {
                        "gameId": str(game_id),
                        "homeTeam": home_team_abbrev,
                        "awayTeam": away_team_abbrev,
                        "players": [],
                        "count": 0,
                        "isLive": True,
                        "message": "Player data not available yet. Data will appear after periods end."
                    }
            except Exception as e:
                logger.error(f"[PLAYERS] Error fetching NHL roster: {e}", exc_info=True)
                return {
                    "gameId": str(game_id),
                    "homeTeam": "",
                    "awayTeam": "",
                    "players": [],
                    "count": 0,
                    "isLive": True,
                    "message": "Error fetching roster. Please try again later."
                }
        else:
            # Game is not live/scheduled and no NST data
            # Try to fetch roster anyway as a last resort
            logger.info(f"[PLAYERS] Game {game_id} is not live/scheduled, attempting to fetch roster from NHL API anyway")
            try:
                roster_players = fetch_nhl_roster(game_id, client)
                
                if roster_players:
                    pbp = client.get_game_play_by_play(game_id, use_cache=True)
                    home_team_abbrev = ""
                    away_team_abbrev = ""
                    
                    if validate_pbp_structure(pbp):
                        home_team_obj = pbp.get('homeTeam', {})
                        away_team_obj = pbp.get('awayTeam', {})
                        
                        if isinstance(home_team_obj, dict):
                            home_team_abbrev = home_team_obj.get('abbrev', '')
                        if isinstance(away_team_obj, dict):
                            away_team_abbrev = away_team_obj.get('abbrev', '')
                    
                    logger.info(f"[PLAYERS] Returning {len(roster_players)} players from NHL roster for non-live game")
                    return {
                        "gameId": str(game_id),
                        "homeTeam": home_team_abbrev,
                        "awayTeam": away_team_abbrev,
                        "players": roster_players,
                        "count": len(roster_players),
                        "isLive": False,
                        "hasRatings": False,
                        "message": "Roster loaded from NHL API."
                    }
            except Exception as e:
                logger.warning(f"[PLAYERS] Could not fetch roster for non-live game: {e}")
            
            # If we still have no data, raise 404
            logger.warning(f"[PLAYERS] Game {game_id} has no player data available")
            raise HTTPException(
                status_code=404,
                detail=f"No player data found for game {game_id}"
            )
    
    # Process NST data
    logger.debug(f"[PLAYERS] Processing {len(processed_df)} rows from NST data")
    
    # Extract teams from data
    home_team, away_team = get_team_abbrevs_from_df(processed_df)
    
    # Fallback: get from schedule
    if not home_team or not away_team:
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            
            game_info = None
            for date in [today, yesterday]:
                games = get_games_for_date(date)
                for game in games:
                    if game["gamePk"] == game_id:
                        game_info = game
                        break
                if game_info:
                    break
            
            if game_info:
                home_team = game_info.get("home_team") or game_info.get("homeAbbrev") or home_team
                away_team = game_info.get("away_team") or game_info.get("awayAbbrev") or away_team
        except Exception as e:
            logger.warning(f"[PLAYERS] Could not fetch game info: {e}")
    
    # Get NHL roster to match playerIds
    pbp = None
    roster_dict = {}  # Map player name -> playerId
    try:
        pbp = client.get_game_play_by_play(game_id, use_cache=True)
        if validate_pbp_structure(pbp):
            roster_dict = get_roster_dict(pbp)
            logger.debug(f"[PLAYERS] Created roster dict with {len(roster_dict)} players")
    except Exception as e:
        logger.warning(f"[PLAYERS] Error getting roster dict: {e}")
    
    # Process players from NST data
    players = []
    df_dict = processed_df.to_dict("records")
    
    for idx, row in enumerate(df_dict):
        try:
            player_data = format_player_from_nst(row, roster_dict)
            if player_data:
                player_data["id"] = str(idx + 1)  # Override with sequential ID
                players.append(player_data)
        except Exception as e:
            logger.warning(f"[PLAYERS] Error formatting player {idx}: {e}")
            continue
    
    result = {
        "gameId": str(game_id),
        "homeTeam": home_team,
        "awayTeam": away_team,
        "players": players,
        "count": len(players)
    }
    
    if is_live:
        result["isLive"] = True
    
    return result


def get_debug_data_for_game(game_id: int, client) -> Dict:
    """Collect debug data for a game (boxscore, play-by-play, NST, Moneypuck structures)."""
    logger.info(f"[DEBUG] Debug request for game {game_id}")
    
    result = {
        "gameId": str(game_id),
        "boxscore": {},
        "playByPlay": {},
        "errors": []
    }
    
    # Get boxscore
    boxscore = None
    try:
        boxscore = client.get_game_boxscore(game_id, use_cache=False)
        if boxscore:
            result["boxscore"] = {
                "type": type(boxscore).__name__,
                "keys": list(boxscore.keys())[:20] if isinstance(boxscore, dict) else [],
                "isLive": client.is_game_live(boxscore) if isinstance(boxscore, dict) else False
            }
            # Check for roster in boxscore
            if isinstance(boxscore, dict):
                home_team = boxscore.get('homeTeam', {})
                away_team = boxscore.get('awayTeam', {})
                if isinstance(home_team, dict):
                    result["boxscore"]["homeTeamKeys"] = list(home_team.keys())[:10]
                    if 'skaters' in home_team:
                        skaters = home_team.get('skaters', [])
                        if isinstance(skaters, list) and len(skaters) > 0:
                            result["boxscore"]["sampleSkatersKeys"] = list(skaters[0].keys())[:10] if isinstance(skaters[0], dict) else []
        else:
            result["errors"].append("Boxscore is None")
    except Exception as e:
        result["errors"].append(f"Boxscore error: {str(e)}")
    
    # Get play-by-play
    try:
        pbp = client.get_game_play_by_play(game_id, use_cache=False)
        if pbp:
            result["playByPlay"] = {
                "type": type(pbp).__name__,
                "keys": list(pbp.keys())[:20] if isinstance(pbp, dict) else []
            }
            # Check for rosterSpots
            if isinstance(pbp, dict):
                roster_spots = pbp.get('rosterSpots')
                result["playByPlay"]["rosterSpots"] = {
                    "exists": roster_spots is not None,
                    "type": type(roster_spots).__name__ if roster_spots is not None else None,
                    "count": len(roster_spots) if isinstance(roster_spots, list) else None
                }
                
                # Check playerByGameStats in boxscore
                if isinstance(boxscore, dict):
                    pbg_stats = boxscore.get('playerByGameStats')
                    result["boxscore"]["playerByGameStats"] = {
                        "exists": pbg_stats is not None,
                        "type": type(pbg_stats).__name__ if pbg_stats is not None else None,
                        "count": len(pbg_stats) if isinstance(pbg_stats, (list, dict)) else None
                    }
                    
                    if isinstance(pbg_stats, dict):
                        # Check if keys are player IDs or team names
                        keys_list = list(pbg_stats.keys())[:10]
                        result["boxscore"]["playerByGameStats"]["keys"] = keys_list
                        first_key = keys_list[0] if keys_list else None
                        if first_key:
                            is_player_id_key = isinstance(first_key, (int, str)) and str(first_key).isdigit()
                            result["boxscore"]["playerByGameStats"]["keysArePlayerIds"] = is_player_id_key
                            
                            # Get sample entry
                            if is_player_id_key:
                                # Keys are player IDs - get first player's stats
                                sample_key = keys_list[0]
                                sample_stat = pbg_stats.get(sample_key)
                            else:
                                # Keys are team names - get first team's first player
                                sample_key = keys_list[0]
                                team_stats = pbg_stats.get(sample_key)
                                if isinstance(team_stats, list) and len(team_stats) > 0:
                                    sample_stat = team_stats[0]
                                elif isinstance(team_stats, dict):
                                    # Nested dict - get first value that's a list
                                    for v in team_stats.values():
                                        if isinstance(v, list) and len(v) > 0:
                                            sample_stat = v[0]
                                            break
                                    else:
                                        sample_stat = None
                                else:
                                    sample_stat = None
                            
                            if sample_stat and isinstance(sample_stat, dict):
                                result["boxscore"]["samplePlayerStatKeys"] = list(sample_stat.keys())[:30]
                                result["boxscore"]["samplePlayerStat"] = {
                                    "playerId": sample_stat.get('playerId'),
                                    "goals": sample_stat.get('goals'),
                                    "assists": sample_stat.get('assists'),
                                    "points": sample_stat.get('points'),
                                    "toi": sample_stat.get('toi'),
                                    "shots": sample_stat.get('shots'),
                                    "hits": sample_stat.get('hits'),
                                    "blockedShots": sample_stat.get('blockedShots')
                                }
                    
                    elif isinstance(pbg_stats, list) and len(pbg_stats) > 0:
                        sample_stat = pbg_stats[0]
                        if isinstance(sample_stat, dict):
                            result["boxscore"]["samplePlayerStatKeys"] = list(sample_stat.keys())[:30]
                            result["boxscore"]["samplePlayerStat"] = {
                                "playerId": sample_stat.get('playerId'),
                                "goals": sample_stat.get('goals'),
                                "assists": sample_stat.get('assists'),
                                "points": sample_stat.get('points'),
                                "toi": sample_stat.get('toi'),
                                "shots": sample_stat.get('shots'),
                                "hits": sample_stat.get('hits'),
                                "blockedShots": sample_stat.get('blockedShots')
                            }
                if isinstance(roster_spots, list) and len(roster_spots) > 0:
                    sample_spot = roster_spots[0]
                    if isinstance(sample_spot, dict):
                        result["playByPlay"]["sampleSpotKeys"] = list(sample_spot.keys())[:15]
                        result["playByPlay"]["sampleSpot"] = {
                            "playerId": sample_spot.get('playerId'),
                            "firstName": sample_spot.get('firstName'),
                            "lastName": sample_spot.get('lastName'),
                            "positionCode": sample_spot.get('positionCode'),
                            "teamId": sample_spot.get('teamId')
                        }
                
                # Check teams
                home_team = pbp.get('homeTeam', {})
                away_team = pbp.get('awayTeam', {})
                if isinstance(home_team, dict):
                    result["playByPlay"]["homeTeam"] = {
                        "keys": list(home_team.keys())[:10],
                        "id": home_team.get('id'),
                        "abbrev": home_team.get('abbrev')
                    }
                if isinstance(away_team, dict):
                    result["playByPlay"]["awayTeam"] = {
                        "keys": list(away_team.keys())[:10],
                        "id": away_team.get('id'),
                        "abbrev": away_team.get('abbrev')
                    }
        else:
            result["errors"].append("Play-by-play is None")
    except Exception as e:
        result["errors"].append(f"Play-by-play error: {str(e)}")
    
    # Check NST data
    try:
        processed_df = process_game_players(game_id, season=None, force=False)
        if not processed_df.empty:
            result["nst"] = {
                "exists": True,
                "rowCount": len(processed_df),
                "columns": list(processed_df.columns)[:30],
                "samplePlayerNames": [str(row.get("player", row.get("_player_name", ""))) for _, row in processed_df.head(5).iterrows()]
            }
        else:
            result["nst"] = {
                "exists": False,
                "message": "NST DataFrame is empty (game may be live or data not available)"
            }
    except ValueError as e:
        result["nst"] = {
            "exists": False,
            "message": f"No NST data available: {str(e)}"
        }
    except Exception as e:
        result["nst"] = {
            "exists": False,
            "error": str(e)
        }
    
    # Check Moneypuck data
    try:
        moneypuck_data = get_cached_advanced_stats(game_id)
        if moneypuck_data:
            result["moneypuck"] = {
                "exists": True,
                "keys": list(moneypuck_data.keys())[:20],
                "type": type(moneypuck_data).__name__
            }
            # Check for player tables
            for key, value in list(moneypuck_data.items())[:5]:
                if isinstance(value, list) and len(value) > 0:
                    if isinstance(value[0], dict):
                        result["moneypuck"]["sampleTable"] = {
                            "key": key,
                            "rowCount": len(value),
                            "sampleRowKeys": list(value[0].keys())[:15] if value[0] else []
                        }
                        break
        else:
            result["moneypuck"] = {
                "exists": False,
                "message": "No cached Moneypuck data available"
            }
    except Exception as e:
        result["moneypuck"] = {
            "exists": False,
            "error": str(e)
        }
    
    return result


def get_raw_players_for_game(game_id: int, season: Optional[str], sort_by: str, team_filter: Optional[str], force: bool) -> Dict:
    """Get raw scraped player data for a specific game with all available columns."""
    logger.info(f"Request for raw player data for game {game_id} (force={force})")
    
    today = datetime.now().strftime("%Y-%m-%d")
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    
    game_info = None
    for date in [today, yesterday]:
        games = get_games_for_date(date)
        for game in games:
            if game["gamePk"] == game_id:
                game_info = game
                break
        if game_info:
            break
    
    if not game_info:
        raise HTTPException(
            status_code=404,
            detail=f"Could not find game info for game {game_id}"
        )
    
    home_team = game_info.get("home_team") or game_info.get("homeAbbrev") or ""
    away_team = game_info.get("away_team") or game_info.get("awayAbbrev") or ""
    
    processed_df = process_game_players(game_id, season=season, force=force)
    
    raw_players = []
    for _, row in processed_df.iterrows():
        player_data = {}
        for col in processed_df.columns:
            try:
                value = row.get(col)
                if pd.notna(value):
                    if isinstance(value, (int, float)):
                        player_data[str(col)] = float(value) if isinstance(value, float) else int(value)
                    else:
                        player_data[str(col)] = str(value)
            except:
                pass
        
        team = player_data.get("team", "") or player_data.get("team_abbrev", "") or player_data.get("team_full", "")
        if team_filter and team.upper() != team_filter.upper():
            continue
        
        raw_players.append(player_data)
    
    # Sort
    if sort_by == "team":
        raw_players.sort(key=lambda x: (x.get("team", ""), x.get("_player_name", "")))
    elif sort_by == "position":
        raw_players.sort(key=lambda x: (x.get("_position", ""), x.get("_player_name", "")))
    elif sort_by == "name":
        raw_players.sort(key=lambda x: x.get("_player_name", ""))
    elif sort_by == "rating":
        raw_players.sort(key=lambda x: float(x.get("rating", 0)) if isinstance(x.get("rating"), (int, float)) else 0, reverse=True)
    else:
        raw_players.sort(key=lambda x: (x.get("team", ""), x.get("_player_name", "")))
    
    raw_csv_path = get_raw_csv_path(game_id)
    players_csv_path = get_players_csv_path(game_id)
    raw_rows = 0
    if raw_csv_path.exists():
        try:
            raw_df = pd.read_csv(raw_csv_path)
            raw_rows = len(raw_df)
        except:
            pass
    
    return {
        "gameId": str(game_id),
        "homeTeam": home_team,
        "awayTeam": away_team,
        "sortBy": sort_by,
        "teamFilter": team_filter,
        "columns": [str(c) for c in processed_df.columns],
        "players": raw_players,
        "count": len(raw_players),
        "rawRows": raw_rows,
        "playerCount": len(raw_players),
        "csvFiles": {
            "raw": str(raw_csv_path),
            "players": str(players_csv_path)
        }
    }


def get_player_stats_aggregated(game_id: int, player_id: int, client) -> Dict:
    """Get comprehensive player stats from NHL API, NST, and Moneypuck."""
    logger.info(f"[STATS] Request for player {player_id} stats in game {game_id}")
    
    # Get player info and game data
    logger.info(f"[STATS] Fetching boxscore and play-by-play for game {game_id}")
    boxscore = client.get_game_boxscore(game_id, use_cache=True)
    pbp = client.get_game_play_by_play(game_id, use_cache=True)
    
    # Log boxscore structure
    if boxscore:
        logger.info(f"[STATS] Boxscore type: {type(boxscore)}, keys: {list(boxscore.keys())[:15]}")
        if 'playerByGameStats' in boxscore:
            pbg_stats = boxscore['playerByGameStats']
            logger.info(f"[STATS] playerByGameStats type: {type(pbg_stats)}, count: {len(pbg_stats) if isinstance(pbg_stats, (list, dict)) else 'N/A'}")
            if isinstance(pbg_stats, list) and len(pbg_stats) > 0:
                sample_keys = list(pbg_stats[0].keys())[:10] if isinstance(pbg_stats[0], dict) else []
                logger.info(f"[STATS] Sample playerByGameStats keys: {sample_keys}")
            elif isinstance(pbg_stats, dict):
                logger.info(f"[STATS] playerByGameStats dict keys (first 10): {list(pbg_stats.keys())[:10]}")
        else:
            logger.warning(f"[STATS] playerByGameStats not found in boxscore")
    else:
        logger.warning(f"[STATS] Boxscore is None or empty for game {game_id}")
    
    player_info = client.get_player_info(player_id)
    
    # Get player name and team from roster
    player_name = "UNKNOWN"
    team_abbrev = ""
    position = "F"
    
    if pbp:
        roster_spots = pbp.get('rosterSpots', [])
        logger.info(f"[STATS] Found {len(roster_spots)} roster spots in play-by-play")
        for spot in roster_spots:
            if spot.get('playerId') == player_id:
                first_name = spot.get('firstName', {}).get('default', '') if isinstance(spot.get('firstName'), dict) else ''
                last_name = spot.get('lastName', {}).get('default', '') if isinstance(spot.get('lastName'), dict) else ''
                player_name = f"{first_name} {last_name}".strip().upper()
                position_code = spot.get('positionCode', 'F')
                position = position_code if position_code in ['C', 'LW', 'RW', 'F', 'D', 'G'] else 'F'
                
                team_id = spot.get('teamId')
                home_team = pbp.get('homeTeam', {})
                away_team = pbp.get('awayTeam', {})
                if isinstance(home_team, dict) and home_team.get('id') == team_id:
                    team_abbrev = home_team.get('abbrev', '')
                elif isinstance(away_team, dict) and away_team.get('id') == team_id:
                    team_abbrev = away_team.get('abbrev', '')
                logger.info(f"[STATS] Found player in roster: {player_name} ({team_abbrev}, {position})")
                break
    
    # If not found in roster, try player_info
    if player_name == "UNKNOWN" and player_info:
        first_name = player_info.get('firstName', {}).get('default', '') if isinstance(player_info.get('firstName'), dict) else ''
        last_name = player_info.get('lastName', {}).get('default', '') if isinstance(player_info.get('lastName'), dict) else ''
        player_name = f"{first_name} {last_name}".strip().upper()
        logger.info(f"[STATS] Found player name from player_info: {player_name}")
    
    if player_name == "UNKNOWN":
        logger.warning(f"[STATS] Could not determine player name for playerId {player_id}")
    
    # Extract NHL API stats
    logger.info(f"[STATS] Extracting NHL API stats for player {player_id} ({player_name})")
    nhl_stats = extract_nhl_player_stats(boxscore, player_id)
    if nhl_stats:
        logger.info(f"[STATS] NHL stats extracted successfully: {list(nhl_stats.keys())[:10]}")
        logger.info(f"[STATS] Sample NHL stats: goals={nhl_stats.get('goals')}, assists={nhl_stats.get('assists')}, toi={nhl_stats.get('toi')}")
    else:
        logger.warning(f"[STATS] No NHL stats found for player {player_id} ({player_name}) in boxscore")
    
    # Extract NST stats
    nst_stats = None
    nst_data_exists = False
    try:
        logger.info(f"[STATS] Attempting to extract NST stats for {player_name}")
        processed_df = process_game_players(game_id, season=None, force=False)
        if not processed_df.empty:
            nst_data_exists = True
            logger.info(f"[STATS] NST DataFrame has {len(processed_df)} rows, columns: {list(processed_df.columns)[:10]}")
            # Log sample player names from NST data
            name_cols = [col for col in ['player', '_player_name', 'Player', 'PLAYER', 'name', 'Name'] if col in processed_df.columns]
            if name_cols:
                sample_names = [str(row.get(name_cols[0], "")) for _, row in processed_df.head(5).iterrows()]
                logger.info(f"[STATS] Sample NST player names: {sample_names}")
            
            nst_stats = extract_nst_player_stats(processed_df, player_name)
            if nst_stats:
                logger.info(f"[STATS] NST stats extracted successfully: {list(nst_stats.keys())[:10]}")
            else:
                logger.warning(f"[STATS] No NST stats found for {player_name} - player name may not match NST data")
        else:
            logger.warning(f"[STATS] NST DataFrame is empty for game {game_id}")
    except ValueError as e:
        # Expected for live games without NST data
        error_msg = str(e)
        logger.info(f"[STATS] No NST data available for game {game_id}: {error_msg}")
        if "No player data found" in error_msg:
            logger.info(f"[STATS] This is expected for live games or games that haven't been scraped yet")
    except Exception as e:
        logger.error(f"[STATS] Error extracting NST stats for {player_name}: {e}", exc_info=True)
    
    # Extract Moneypuck stats
    moneypuck_stats = None
    moneypuck_data_exists = False
    try:
        logger.info(f"[STATS] Attempting to extract Moneypuck stats for {player_name}")
        moneypuck_data = get_cached_advanced_stats(game_id)
        if moneypuck_data:
            moneypuck_data_exists = True
            logger.info(f"[STATS] Moneypuck data found, keys: {list(moneypuck_data.keys())[:10]}")
            moneypuck_stats = extract_moneypuck_player_stats(moneypuck_data, player_name)
            if moneypuck_stats:
                logger.info(f"[STATS] Moneypuck stats extracted successfully: {list(moneypuck_stats.keys())[:10]}")
            else:
                logger.warning(f"[STATS] No Moneypuck stats found for {player_name} - player name may not match Moneypuck data")
        else:
            logger.info(f"[STATS] No Moneypuck data cached for game {game_id} (game may not be finished or not scraped yet)")
    except Exception as e:
        logger.error(f"[STATS] Error extracting Moneypuck stats for {player_name}: {e}", exc_info=True)
    
    # Summary log
    logger.info(f"[STATS] Summary for {player_name} (ID: {player_id}): NHL={nhl_stats is not None}, NST={nst_stats is not None} (data exists: {nst_data_exists}), Moneypuck={moneypuck_stats is not None} (data exists: {moneypuck_data_exists})")
    
    # Create consolidated stats summary
    stats_summary = create_stats_summary(nhl_stats, nst_stats, moneypuck_stats)
    logger.info(f"[STATS] Stats summary: {stats_summary}")
    
    result = {
        "playerId": player_id,
        "playerName": player_name,
        "teamAbbrev": team_abbrev,
        "position": position,
        "statsSummary": stats_summary
    }
    
    if nhl_stats:
        result["nhlApi"] = nhl_stats
    if nst_stats:
        result["nst"] = nst_stats
    if moneypuck_stats:
        result["moneypuck"] = moneypuck_stats
    
    return result

