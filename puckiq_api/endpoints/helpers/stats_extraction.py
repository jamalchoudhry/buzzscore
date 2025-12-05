"""Player statistics extraction from multiple sources."""

import logging
import re
from typing import Optional, Dict
import pandas as pd
from difflib import get_close_matches

logger = logging.getLogger(__name__)


def extract_nhl_player_stats(boxscore: Dict, player_id: int) -> Optional[Dict]:
    """Extract player stats from NHL API boxscore."""
    if not boxscore or not isinstance(boxscore, dict):
        logger.warning(f"[STATS] Boxscore is None or not a dict for playerId {player_id}")
        return None
    
    logger.info(f"[STATS] Extracting NHL stats for playerId {player_id}")
    
    # Try playerByGameStats first (newer structure)
    player_stats = None
    player_by_game_stats = boxscore.get('playerByGameStats', {})
    match_location = None
    
    # playerByGameStats can be a dict (keyed by player ID or team) or a list
    if isinstance(player_by_game_stats, dict):
        logger.info(f"[STATS] playerByGameStats is a dict with {len(player_by_game_stats)} keys: {list(player_by_game_stats.keys())[:10]}")
        
        # Check if keys are player IDs (integers or string representations)
        first_key = next(iter(player_by_game_stats.keys())) if player_by_game_stats else None
        if first_key and (isinstance(first_key, (int, str)) and str(first_key).isdigit()):
            # Keys are player IDs - direct lookup
            logger.info(f"[STATS] playerByGameStats keys are player IDs, trying direct lookup for {player_id}")
            player_stats = player_by_game_stats.get(player_id) or player_by_game_stats.get(str(player_id))
            if player_stats:
                match_location = "playerByGameStats (direct key lookup)"
                logger.info(f"[STATS] Found player in {match_location}")
        else:
            # Keys are team names - existing nested logic
            logger.info(f"[STATS] playerByGameStats keys are team names, searching nested structure")
            for team_key, team_stats in player_by_game_stats.items():
                if isinstance(team_stats, list):
                    logger.info(f"[STATS] Checking team '{team_key}' with {len(team_stats)} players")
                    for player_stat in team_stats:
                        if isinstance(player_stat, dict) and player_stat.get('playerId') == player_id:
                            player_stats = player_stat
                            match_location = f"playerByGameStats[{team_key}]"
                            logger.info(f"[STATS] Found player in {match_location}")
                            break
                    if player_stats:
                        break
                elif isinstance(team_stats, dict):
                    # Might be nested dict structure
                    logger.info(f"[STATS] Checking nested dict structure for team '{team_key}'")
                    for stat_key, stat_value in team_stats.items():
                        if isinstance(stat_value, list):
                            for player_stat in stat_value:
                                if isinstance(player_stat, dict) and player_stat.get('playerId') == player_id:
                                    player_stats = player_stat
                                    match_location = f"playerByGameStats[{team_key}][{stat_key}]"
                                    logger.info(f"[STATS] Found player in {match_location}")
                                    break
                            if player_stats:
                                break
                    if player_stats:
                        break
    elif isinstance(player_by_game_stats, list):
        logger.info(f"[STATS] playerByGameStats is a list with {len(player_by_game_stats)} entries")
        for player_stat in player_by_game_stats:
            if isinstance(player_stat, dict) and player_stat.get('playerId') == player_id:
                player_stats = player_stat
                match_location = "playerByGameStats (list)"
                logger.info(f"[STATS] Found player in {match_location}")
                break
    else:
        logger.warning(f"[STATS] playerByGameStats is unexpected type: {type(player_by_game_stats)}")
    
    # Fallback: Try home/away team skaters/goalies (older structure)
    if not player_stats:
        logger.info(f"[STATS] Trying fallback: homeTeam/awayTeam skaters/goalies")
        home_team = boxscore.get('homeTeam', {})
        if isinstance(home_team, dict):
            skaters = home_team.get('skaters', [])
            if isinstance(skaters, list):
                logger.info(f"[STATS] Checking homeTeam.skaters ({len(skaters)} players)")
                for skater in skaters:
                    if isinstance(skater, dict) and skater.get('playerId') == player_id:
                        player_stats = skater
                        match_location = "homeTeam.skaters"
                        logger.info(f"[STATS] Found player in {match_location}")
                        break
            
            if not player_stats:
                goalies = home_team.get('goalies', [])
                if isinstance(goalies, list):
                    logger.info(f"[STATS] Checking homeTeam.goalies ({len(goalies)} players)")
                    for goalie in goalies:
                        if isinstance(goalie, dict) and goalie.get('playerId') == player_id:
                            player_stats = goalie
                            match_location = "homeTeam.goalies"
                            logger.info(f"[STATS] Found player in {match_location}")
                            break
    
    if not player_stats:
        away_team = boxscore.get('awayTeam', {})
        if isinstance(away_team, dict):
            skaters = away_team.get('skaters', [])
            if isinstance(skaters, list):
                logger.info(f"[STATS] Checking awayTeam.skaters ({len(skaters)} players)")
                for skater in skaters:
                    if isinstance(skater, dict) and skater.get('playerId') == player_id:
                        player_stats = skater
                        match_location = "awayTeam.skaters"
                        logger.info(f"[STATS] Found player in {match_location}")
                        break
            
            if not player_stats:
                goalies = away_team.get('goalies', [])
                if isinstance(goalies, list):
                    logger.info(f"[STATS] Checking awayTeam.goalies ({len(goalies)} players)")
                    for goalie in goalies:
                        if isinstance(goalie, dict) and goalie.get('playerId') == player_id:
                            player_stats = goalie
                            match_location = "awayTeam.goalies"
                            logger.info(f"[STATS] Found player in {match_location}")
                            break
    
    if not player_stats:
        logger.warning(f"[STATS] No player stats found for playerId {player_id} in boxscore after checking all locations")
        return None
    
    logger.info(f"[STATS] Player stats found in {match_location}")
    
    # Log all available keys to understand structure
    logger.info(f"[STATS] Player stats top-level keys: {list(player_stats.keys())[:20]}")
    
    # Check for nested stat structures (skaterStats, goalieStats, stats)
    nested_stats_found = []
    
    # Check for skaterStats
    if 'skaterStats' in player_stats and isinstance(player_stats['skaterStats'], dict):
        skater_stats = player_stats['skaterStats']
        logger.info(f"[STATS] Found nested 'skaterStats' dict with keys: {list(skater_stats.keys())[:15]}")
        nested_stats_found.append('skaterStats')
        player_stats = {**player_stats, **skater_stats}  # Merge skaterStats into parent
    
    # Check for goalieStats
    if 'goalieStats' in player_stats and isinstance(player_stats['goalieStats'], dict):
        goalie_stats = player_stats['goalieStats']
        logger.info(f"[STATS] Found nested 'goalieStats' dict with keys: {list(goalie_stats.keys())[:15]}")
        nested_stats_found.append('goalieStats')
        player_stats = {**player_stats, **goalie_stats}  # Merge goalieStats into parent
    
    # Check for generic stats dict
    if 'stats' in player_stats and isinstance(player_stats['stats'], dict):
        stats_dict = player_stats['stats']
        logger.info(f"[STATS] Found nested 'stats' dict with keys: {list(stats_dict.keys())[:15]}")
        nested_stats_found.append('stats')
        player_stats = {**player_stats, **stats_dict}  # Merge stats dict
    
    # Check for stats array (sometimes stats is a list)
    if 'stats' in player_stats and isinstance(player_stats['stats'], list):
        logger.info(f"[STATS] Found 'stats' as a list with {len(player_stats['stats'])} entries")
        # Try to extract from first entry if it's a dict
        if len(player_stats['stats']) > 0 and isinstance(player_stats['stats'][0], dict):
            stats_dict = player_stats['stats'][0]
            logger.info(f"[STATS] Extracting from first stats entry with keys: {list(stats_dict.keys())[:15]}")
            nested_stats_found.append('stats[0]')
            player_stats = {**player_stats, **stats_dict}
    
    if nested_stats_found:
        logger.info(f"[STATS] Merged nested stat structures: {', '.join(nested_stats_found)}")
    else:
        logger.info(f"[STATS] No nested stat structures found (skaterStats/goalieStats/stats)")
    
    # Log final keys after merging
    logger.info(f"[STATS] Final player stats keys after merging: {list(player_stats.keys())[:25]}")
    
    # Extract stats - handle different field names
    stats = {}
    
    # Helper function to safely extract numeric values
    def get_numeric_value(data: Dict, *keys, default=0):
        """Try multiple keys and return first non-None numeric value."""
        for key in keys:
            val = data.get(key)
            if val is not None:
                try:
                    return int(val) if isinstance(val, (int, float)) else int(str(val))
                except (ValueError, TypeError):
                    continue
        return default
    
    def get_string_value(data: Dict, *keys, default=''):
        """Try multiple keys and return first non-None string value."""
        for key in keys:
            val = data.get(key)
            if val is not None:
                return str(val)
        return default
    
    # Common stats (try multiple field name variations)
    stats['goals'] = get_numeric_value(player_stats, 'goals', 'g', 'G', default=0)
    stats['assists'] = get_numeric_value(player_stats, 'assists', 'a', 'A', default=0)
    stats['points'] = get_numeric_value(player_stats, 'points', 'p', 'P', default=0)
    stats['plusMinus'] = get_numeric_value(player_stats, 'plusMinus', 'plusminus', 'plus_minus', '+/-', default=0)
    stats['shots'] = get_numeric_value(player_stats, 'shots', 'sog', 'shotsOnGoal', 'Shots', 'SOG', default=0)
    stats['toi'] = get_string_value(player_stats, 'toi', 'timeOnIce', 'time_on_ice', 'TOI', default='0:00')
    stats['pim'] = get_numeric_value(player_stats, 'pim', 'penaltyMinutes', 'penalty_minutes', 'PIM', default=0)
    stats['blockedShots'] = get_numeric_value(player_stats, 'blockedShots', 'blocks', 'blocked_shots', 'BS', default=0)
    stats['hits'] = get_numeric_value(player_stats, 'hits', 'Hits', 'H', default=0)
    stats['takeaways'] = get_numeric_value(player_stats, 'takeaways', 'takeAways', 'take_aways', 'TA', default=0)
    stats['giveaways'] = get_numeric_value(player_stats, 'giveaways', 'giveAways', 'give_aways', 'GA', default=0)
    
    # Faceoff stats (for centers)
    stats['faceoffWins'] = get_numeric_value(player_stats, 'faceoffWins', 'faceOffWins', 'faceoff_wins', 'FOW', default=0)
    stats['faceoffLosses'] = get_numeric_value(player_stats, 'faceoffLosses', 'faceOffLosses', 'faceoff_losses', 'FOL', default=0)
    
    # Goalie stats
    stats['saves'] = get_numeric_value(player_stats, 'saves', 'Saves', 'SV', default=0)
    stats['goalsAgainst'] = get_numeric_value(player_stats, 'goalsAgainst', 'ga', 'goals_against', 'GA', default=0)
    save_pct = player_stats.get('savePercentage') or player_stats.get('savePct') or player_stats.get('save_percentage')
    if save_pct is not None:
        try:
            stats['savePercentage'] = float(save_pct)
        except (ValueError, TypeError):
            stats['savePercentage'] = 0.0
    else:
        stats['savePercentage'] = 0.0
    
    # Filter out zero/empty values but keep structure for frontend
    # Frontend will handle displaying N/A for zero values
    return stats


def extract_nst_player_stats(processed_df: pd.DataFrame, player_name: str) -> Optional[Dict]:
    """Extract NST stats for a player from processed DataFrame."""
    if processed_df.empty:
        logger.warning(f"[STATS] NST DataFrame is empty")
        return None
    
    # Normalize player name for matching
    player_name_upper = player_name.upper().strip()
    logger.info(f"[STATS] Searching for NST player: '{player_name}' (normalized: '{player_name_upper}')")
    
    # Try multiple name columns
    name_columns = ['player', '_player_name', 'Player', 'PLAYER', 'name', 'Name', 'NAME']
    available_name_cols = [col for col in name_columns if col in processed_df.columns]
    logger.info(f"[STATS] Available name columns in NST data: {available_name_cols}")
    
    if not available_name_cols:
        logger.warning(f"[STATS] No name columns found in NST DataFrame. Available columns: {list(processed_df.columns)[:10]}")
        return None
    
    player_row = None
    match_method = None
    
    # Try exact match first
    for col in available_name_cols:
        for _, row in processed_df.iterrows():
            row_name = str(row.get(col, "")).strip().upper()
            if row_name == player_name_upper:
                player_row = row
                match_method = f"exact match in column '{col}'"
                logger.info(f"[STATS] Found {match_method}: '{row_name}'")
                break
        if player_row is not None:
            break
    
    # Try last name only match
    if player_row is None:
        player_last = player_name_upper.split()[-1] if ' ' in player_name_upper else player_name_upper
        if len(player_last) > 3:  # Only try if last name is meaningful
            logger.info(f"[STATS] Trying last name match: '{player_last}'")
            for col in available_name_cols:
                for _, row in processed_df.iterrows():
                    row_name = str(row.get(col, "")).strip().upper()
                    row_last = row_name.split()[-1] if ' ' in row_name else row_name
                    if row_last == player_last:
                        player_row = row
                        match_method = f"last name match in column '{col}'"
                        logger.info(f"[STATS] Found {match_method}: '{row_name}' (last: '{row_last}')")
                        break
                if player_row is not None:
                    break
    
    # Try removing punctuation and matching
    if player_row is None:
        player_clean = re.sub(r'[.,\-\']', '', player_name_upper)
        logger.info(f"[STATS] Trying cleaned name match (removed punctuation): '{player_clean}'")
        for col in available_name_cols:
            for _, row in processed_df.iterrows():
                row_name = str(row.get(col, "")).strip().upper()
                row_clean = re.sub(r'[.,\-\']', '', row_name)
                if row_clean == player_clean and len(player_clean) > 3:
                    player_row = row
                    match_method = f"cleaned match (no punctuation) in column '{col}'"
                    logger.info(f"[STATS] Found {match_method}: '{row_name}' (cleaned: '{row_clean}')")
                    break
            if player_row is not None:
                break
    
    # Try fuzzy matching (≥90% similarity)
    if player_row is None:
        logger.info(f"[STATS] Trying fuzzy match (≥90% similarity)")
        # Collect all candidate names from the first available column
        candidate_names = []
        candidate_rows = []
        for col in available_name_cols[:1]:  # Use first available column
            for idx, row in processed_df.iterrows():
                row_name = str(row.get(col, "")).strip().upper()
                if row_name:
                    candidate_names.append(row_name)
                    candidate_rows.append((idx, row))
            break
        
        if candidate_names:
            logger.info(f"[STATS] Searching {len(candidate_names)} candidate names for fuzzy match")
            # Use get_close_matches with cutoff=0.9 (90% similarity)
            matches = get_close_matches(player_name_upper, candidate_names, n=1, cutoff=0.9)
            if matches:
                matched_name = matches[0]
                logger.info(f"[STATS] Fuzzy match found: '{player_name_upper}' → '{matched_name}'")
                # Find the row with this matched name
                for idx, row in candidate_rows:
                    row_name = str(row.get(available_name_cols[0], "")).strip().upper()
                    if row_name == matched_name:
                        player_row = row
                        match_method = f"fuzzy match (≥90%) in column '{available_name_cols[0]}'"
                        logger.info(f"[STATS] Found {match_method}: '{row_name}'")
                        break
    
    if player_row is None:
        logger.warning(f"[STATS] No NST match found for player '{player_name}' in {len(processed_df)} rows")
        # Log sample player names for debugging
        if len(processed_df) > 0:
            sample_names = []
            for col in available_name_cols[:1]:  # Just first available column
                sample_names = [str(row.get(col, "")) for _, row in processed_df.head(10).iterrows()]
                break
            logger.warning(f"[STATS] Sample player names from NST (first 10): {sample_names}")
            logger.warning(f"[STATS] Searched for: '{player_name_upper}'")
            logger.warning(f"[STATS] Tried: exact, case-insensitive, last-name-only, cleaned (no punctuation), fuzzy (≥90%)")
        return None
    
    logger.info(f"[STATS] Successfully matched player using {match_method}")
    
    stats = {}
    
    # Extract TOI
    toi = 0.0
    for col_name in player_row.keys():
        col_str = str(col_name).upper()
        if 'TOI' in col_str and 'SHOTS AGAINST' not in col_str and 'SAVES' not in col_str and 'PERIOD' not in col_str:
            try:
                toi_val = player_row.get(col_name)
                if pd.notna(toi_val):
                    if isinstance(toi_val, str) and ':' in toi_val:
                        time_parts = toi_val.split(':')
                        if len(time_parts) == 2:
                            toi = float(time_parts[0]) + (float(time_parts[1]) / 60.0)
                            break
                    else:
                        try:
                            toi = float(toi_val)
                            if toi > 0:
                                break
                        except:
                            pass
            except:
                pass
    
    stats['toi'] = round(toi, 2) if toi > 0 else None
    
    # Helper function to get value with fallback column names
    def get_stat_value(col_name, fallback_cols=None, default=None):
        """Get stat value trying primary column name, then fallback columns."""
        if fallback_cols is None:
            fallback_cols = []
        # Try primary column
        val = player_row.get(col_name)
        if pd.notna(val) and val != '' and str(val).strip() not in ['-', 'nan', 'None', '']:
            try:
                val_float = float(val)
                # If value is between 0 and 1, it might be a decimal - check if it should be percentage
                # For now, assume values are already in percentage format (0-100)
                return val_float
            except (ValueError, TypeError):
                pass
        # Try fallback columns
        for fallback_col in fallback_cols:
            val = player_row.get(fallback_col)
            if pd.notna(val) and val != '' and str(val).strip() not in ['-', 'nan', 'None', '']:
                try:
                    val_float = float(val)
                    return val_float
                except (ValueError, TypeError):
                    pass
        return default
    
    # Extract Corsi stats
    cf_val = get_stat_value('CF')
    stats['cf'] = int(cf_val) if cf_val is not None else None
    ca_val = get_stat_value('CA')
    stats['ca'] = int(ca_val) if ca_val is not None else None
    # Try CF% first, then CF% With, then calculate from CF/CA
    cf_percent = get_stat_value('CF%', ['CF% With', 'CF% Without'])
    if cf_percent is None and stats['cf'] is not None and stats['ca'] is not None:
        total = stats['cf'] + stats['ca']
        if total > 0:
            cf_percent = round((stats['cf'] / total) * 100, 1)
        else:
            # If CF and CA are both 0, CF% is 0 (not None)
            cf_percent = 0.0
    # Return 0.0 if value is 0, not None
    stats['cfPercent'] = round(cf_percent, 1) if cf_percent is not None else None
    
    # Extract Fenwick stats
    ff_val = get_stat_value('FF')
    stats['ff'] = int(ff_val) if ff_val is not None else None
    fa_val = get_stat_value('FA')
    stats['fa'] = int(fa_val) if fa_val is not None else None
    # Try FF% first, then FF% With, then calculate from FF/FA
    ff_percent = get_stat_value('FF%', ['FF% With', 'FF% Without'])
    if ff_percent is None and stats['ff'] is not None and stats['fa'] is not None:
        total = stats['ff'] + stats['fa']
        if total > 0:
            ff_percent = round((stats['ff'] / total) * 100, 1)
    stats['ffPercent'] = round(ff_percent, 1) if ff_percent is not None else None
    
    # Extract Shot stats
    sf_val = get_stat_value('SF')
    stats['sf'] = int(sf_val) if sf_val is not None else None
    sa_val = get_stat_value('SA')
    stats['sa'] = int(sa_val) if sa_val is not None else None
    # Try SF% first, then SF% With, then calculate from SF/SA
    sf_percent = get_stat_value('SF%', ['SF% With', 'SF% Without'])
    if sf_percent is None and stats['sf'] is not None and stats['sa'] is not None:
        total = stats['sf'] + stats['sa']
        if total > 0:
            sf_percent = round((stats['sf'] / total) * 100, 1)
    stats['sfPercent'] = round(sf_percent, 1) if sf_percent is not None else None
    
    # Extract Goal stats
    gf_val = get_stat_value('GF')
    stats['gf'] = int(gf_val) if gf_val is not None else None
    ga_val = get_stat_value('GA')
    stats['ga'] = int(ga_val) if ga_val is not None else None
    # Try GF% first, then GF% With, then calculate from GF/GA
    gf_percent = get_stat_value('GF%', ['GF% With', 'GF% Without'])
    if gf_percent is None and stats['gf'] is not None and stats['ga'] is not None:
        total = stats['gf'] + stats['ga']
        if total > 0:
            gf_percent = round((stats['gf'] / total) * 100, 1)
    stats['gfPercent'] = round(gf_percent, 1) if gf_percent is not None else None
    
    # Extract Expected Goals
    xgf_val = get_stat_value('xGF')
    stats['xgf'] = round(xgf_val, 2) if xgf_val is not None else None
    xga_val = get_stat_value('xGA')
    stats['xga'] = round(xga_val, 2) if xga_val is not None else None
    # Try xGF% first, then xGF% With, then calculate from xGF/xGA
    xgf_percent = get_stat_value('xGF%', ['xGF% With', 'xGF% Without'])
    if xgf_percent is None and stats['xgf'] is not None and stats['xga'] is not None:
        total = stats['xgf'] + stats['xga']
        if total > 0:
            xgf_percent = round((stats['xgf'] / total) * 100, 1)
    stats['xgfPercent'] = round(xgf_percent, 1) if xgf_percent is not None else None
    
    # Extract Scoring Chances
    scf_val = get_stat_value('SCF')
    stats['scf'] = int(scf_val) if scf_val is not None else None
    sca_val = get_stat_value('SCA')
    stats['sca'] = int(sca_val) if sca_val is not None else None
    scf_percent = get_stat_value('SCF%')
    if scf_percent is None and stats['scf'] is not None and stats['sca'] is not None:
        total = stats['scf'] + stats['sca']
        if total > 0:
            scf_percent = round((stats['scf'] / total) * 100, 1)
    stats['scfPercent'] = round(scf_percent, 1) if scf_percent is not None else None
    
    # Extract High Danger Chances
    hdcf_val = get_stat_value('HDCF')
    stats['hdcf'] = int(hdcf_val) if hdcf_val is not None else None
    hdca_val = get_stat_value('HDCA')
    stats['hdca'] = int(hdca_val) if hdca_val is not None else None
    hdcf_percent = get_stat_value('HDCF%')
    if hdcf_percent is None and stats['hdcf'] is not None and stats['hdca'] is not None:
        total = stats['hdcf'] + stats['hdca']
        if total > 0:
            hdcf_percent = round((stats['hdcf'] / total) * 100, 1)
    stats['hdcfPercent'] = round(hdcf_percent, 1) if hdcf_percent is not None else None
    
    # Extract PDO
    pdo_val = get_stat_value('PDO')
    stats['pdo'] = round(pdo_val, 3) if pdo_val is not None else None
    
    return stats


def extract_moneypuck_player_stats(moneypuck_data: Dict, player_name: str) -> Optional[Dict]:
    """Extract Moneypuck stats for a player."""
    if not moneypuck_data:
        logger.warning(f"[STATS] Moneypuck data is None or empty")
        return None
    
    logger.info(f"[STATS] Searching for Moneypuck player: '{player_name}'")
    logger.info(f"[STATS] Moneypuck data keys: {list(moneypuck_data.keys())[:15]}")
    
    player_name_upper = player_name.upper().strip()
    stats = {}
    match_method = None
    
    # Try to find player in various data structures
    # 1. Look in tables (list of dicts)
    for key, value in moneypuck_data.items():
        if isinstance(value, list) and len(value) > 0:
            # Check if first item is a dict (table row)
            if isinstance(value[0], dict):
                logger.info(f"[STATS] Checking Moneypuck table '{key}' with {len(value)} rows")
                # Log sample player names from this table
                sample_names = []
                for row in value[:5]:
                    if isinstance(row, dict):
                        for name_field in ['Player', 'player', 'name', 'Name', 'NAME', 'PLAYER']:
                            if name_field in row:
                                sample_names.append(str(row.get(name_field, "")))
                                break
                if sample_names:
                    logger.info(f"[STATS] Sample player names from Moneypuck table '{key}': {sample_names}")
                
                for row in value:
                    if isinstance(row, dict):
                        # Try multiple name field variations
                        row_name = None
                        for name_field in ['Player', 'player', 'name', 'Name', 'NAME', 'PLAYER']:
                            if name_field in row:
                                row_name = str(row.get(name_field, "")).upper().strip()
                                break
                        
                        if row_name:
                            # Try exact match
                            if row_name == player_name_upper:
                                match_method = f"exact match in table '{key}'"
                                logger.info(f"[STATS] Found {match_method}: '{row_name}'")
                                # Extract all available stats
                                stats['xg'] = row.get('xG', row.get('xg', row.get('XG', None)))
                                stats['xgfPercent'] = row.get('xGF%', row.get('xgfPercent', row.get('XGF%', None)))
                                stats['corsiForPercent'] = row.get('CF%', row.get('corsiForPercent', row.get('Corsi%', None)))
                                stats['fenwickForPercent'] = row.get('FF%', row.get('fenwickForPercent', row.get('Fenwick%', None)))
                                stats['pdo'] = row.get('PDO', row.get('pdo', None))
                                stats['individualXg'] = row.get('ixG', row.get('individualXg', row.get('iXG', None)))
                                stats['shotQuality'] = row.get('Shot Quality', row.get('shotQuality', row.get('shot_quality', None)))
                                break
                            # Try removing punctuation
                            elif not stats:
                                player_clean = re.sub(r'[.,\-\']', '', player_name_upper)
                                row_clean = re.sub(r'[.,\-\']', '', row_name)
                                if row_clean == player_clean and len(player_clean) > 3:
                                    match_method = f"cleaned match (no punctuation) in table '{key}'"
                                    logger.info(f"[STATS] Found {match_method}: '{row_name}' (cleaned: '{row_clean}')")
                                    stats['xg'] = row.get('xG', row.get('xg', row.get('XG', None)))
                                    stats['xgfPercent'] = row.get('xGF%', row.get('xgfPercent', row.get('XGF%', None)))
                                    stats['corsiForPercent'] = row.get('CF%', row.get('corsiForPercent', row.get('Corsi%', None)))
                                    stats['fenwickForPercent'] = row.get('FF%', row.get('fenwickForPercent', row.get('Fenwick%', None)))
                                    stats['pdo'] = row.get('PDO', row.get('pdo', None))
                                    stats['individualXg'] = row.get('ixG', row.get('individualXg', row.get('iXG', None)))
                                    stats['shotQuality'] = row.get('Shot Quality', row.get('shotQuality', row.get('shot_quality', None)))
                                    break
                            # Try last name only match
                            elif not stats and ' ' in player_name_upper:
                                player_last = player_name_upper.split()[-1]
                                row_last = row_name.split()[-1] if ' ' in row_name else row_name
                                if player_last == row_last and len(player_last) > 3:
                                    match_method = f"last name match in table '{key}'"
                                    logger.info(f"[STATS] Found {match_method}: '{row_name}' (last: '{row_last}')")
                                    stats['xg'] = row.get('xG', row.get('xg', row.get('XG', None)))
                                    stats['xgfPercent'] = row.get('xGF%', row.get('xgfPercent', row.get('XGF%', None)))
                                    stats['corsiForPercent'] = row.get('CF%', row.get('corsiForPercent', row.get('Corsi%', None)))
                                    stats['fenwickForPercent'] = row.get('FF%', row.get('fenwickForPercent', row.get('Fenwick%', None)))
                                    stats['pdo'] = row.get('PDO', row.get('pdo', None))
                                    stats['individualXg'] = row.get('ixG', row.get('individualXg', row.get('iXG', None)))
                                    stats['shotQuality'] = row.get('Shot Quality', row.get('shotQuality', row.get('shot_quality', None)))
                                    break
                if stats:
                    break
    
    # Try fuzzy matching if no match found yet
    if not stats:
        logger.info(f"[STATS] Trying fuzzy match (≥90% similarity) for Moneypuck")
        # Collect all candidate names from tables
        candidate_names = []
        candidate_rows = []
        for key, value in moneypuck_data.items():
            if isinstance(value, list) and len(value) > 0 and isinstance(value[0], dict):
                for row in value:
                    if isinstance(row, dict):
                        row_name = None
                        for name_field in ['Player', 'player', 'name', 'Name', 'NAME', 'PLAYER']:
                            if name_field in row:
                                row_name = str(row.get(name_field, "")).upper().strip()
                                break
                        if row_name:
                            candidate_names.append(row_name)
                            candidate_rows.append((key, row))
        
        if candidate_names:
            logger.info(f"[STATS] Searching {len(candidate_names)} Moneypuck candidate names for fuzzy match")
            matches = get_close_matches(player_name_upper, candidate_names, n=1, cutoff=0.9)
            if matches:
                matched_name = matches[0]
                logger.info(f"[STATS] Fuzzy match found: '{player_name_upper}' → '{matched_name}'")
                # Find the row with this matched name
                for key, row in candidate_rows:
                    row_name = None
                    for name_field in ['Player', 'player', 'name', 'Name', 'NAME', 'PLAYER']:
                        if name_field in row:
                            row_name = str(row.get(name_field, "")).upper().strip()
                            break
                    if row_name == matched_name:
                        match_method = f"fuzzy match (≥90%) in table '{key}'"
                        logger.info(f"[STATS] Found {match_method}: '{row_name}'")
                        stats['xg'] = row.get('xG', row.get('xg', row.get('XG', None)))
                        stats['xgfPercent'] = row.get('xGF%', row.get('xgfPercent', row.get('XGF%', None)))
                        stats['corsiForPercent'] = row.get('CF%', row.get('corsiForPercent', row.get('Corsi%', None)))
                        stats['fenwickForPercent'] = row.get('FF%', row.get('fenwickForPercent', row.get('Fenwick%', None)))
                        stats['pdo'] = row.get('PDO', row.get('pdo', None))
                        stats['individualXg'] = row.get('ixG', row.get('individualXg', row.get('iXG', None)))
                        stats['shotQuality'] = row.get('Shot Quality', row.get('shotQuality', row.get('shot_quality', None)))
                        break
    
    # 2. Look in nested structures (e.g., players array)
    if not stats:
        logger.info(f"[STATS] Trying nested structures in Moneypuck data")
        for key, value in moneypuck_data.items():
            if isinstance(value, dict):
                # Check for players array
                if 'players' in value and isinstance(value['players'], list):
                    logger.info(f"[STATS] Checking Moneypuck players array in '{key}' with {len(value['players'])} players")
                    for player in value['players']:
                        if isinstance(player, dict):
                            # Try to match player name
                            player_name_field = None
                            for name_field in ['name', 'player', 'playerName', 'Name']:
                                if name_field in player:
                                    player_name_field = str(player.get(name_field, "")).upper().strip()
                                    break
                            
                            if player_name_field and player_name_field == player_name_upper:
                                match_method = f"exact match in players array '{key}'"
                                logger.info(f"[STATS] Found {match_method}: '{player_name_field}'")
                                stats['xg'] = player.get('xG', player.get('xg', None))
                                stats['xgfPercent'] = player.get('xGF%', player.get('xgfPercent', None))
                                stats['corsiForPercent'] = player.get('CF%', player.get('corsiForPercent', None))
                                stats['fenwickForPercent'] = player.get('FF%', player.get('fenwickForPercent', None))
                                stats['pdo'] = player.get('PDO', player.get('pdo', None))
                                stats['individualXg'] = player.get('ixG', player.get('individualXg', None))
                                break
                    if stats:
                        break
    
    if not stats:
        logger.warning(f"[STATS] No Moneypuck stats found for player '{player_name}' after checking all structures")
        logger.warning(f"[STATS] Tried: exact, cleaned (no punctuation), last-name-only, fuzzy (≥90%)")
        return None
    
    logger.info(f"[STATS] Successfully matched Moneypuck player using {match_method}")
    
    # Clean up stats - remove None values but keep structure
    stats = {k: v for k, v in stats.items() if v is not None}
    return stats if stats else None


def create_stats_summary(nhl_stats: Optional[Dict], nst_stats: Optional[Dict], mp_stats: Optional[Dict]) -> str:
    """Create a consolidated, readable stats string for a player."""
    parts = []
    
    # NHL API stats
    if nhl_stats:
        nhl_parts = []
        if nhl_stats.get('goals') is not None:
            nhl_parts.append(f"G {nhl_stats['goals']}")
        if nhl_stats.get('assists') is not None:
            nhl_parts.append(f"A {nhl_stats['assists']}")
        if nhl_stats.get('points') is not None:
            nhl_parts.append(f"P {nhl_stats['points']}")
        if nhl_stats.get('shots') is not None:
            nhl_parts.append(f"S {nhl_stats['shots']}")
        if nhl_stats.get('hits') is not None:
            nhl_parts.append(f"H {nhl_stats['hits']}")
        if nhl_stats.get('toi'):
            nhl_parts.append(f"TOI {nhl_stats['toi']}")
        if nhl_parts:
            parts.append(f"NHL: {' '.join(nhl_parts)}")
    
    # NST stats
    if nst_stats:
        nst_parts = []
        if nst_stats.get('cfPercent') is not None:
            nst_parts.append(f"CF% {nst_stats['cfPercent']}")
        if nst_stats.get('xgfPercent') is not None:
            nst_parts.append(f"xGF% {nst_stats['xgfPercent']}")
        if nst_stats.get('pdo') is not None:
            nst_parts.append(f"PDO {nst_stats['pdo']}")
        if nst_parts:
            parts.append(f"NST: {' '.join(nst_parts)}")
    
    # Moneypuck stats
    if mp_stats:
        mp_parts = []
        if mp_stats.get('xg') is not None:
            mp_parts.append(f"xG {mp_stats['xg']}")
        if mp_stats.get('corsiForPercent') is not None:
            mp_parts.append(f"CF% {mp_stats['corsiForPercent']}")
        if mp_stats.get('xgfPercent') is not None:
            mp_parts.append(f"xGF% {mp_stats['xgfPercent']}")
        if mp_parts:
            parts.append(f"MP: {' '.join(mp_parts)}")
    
    return " | ".join(parts) if parts else "No stats available"

