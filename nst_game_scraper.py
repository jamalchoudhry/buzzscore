"""
Scrape Natural Stat Trick data for individual games.

IMPORTANT: NST's sit= parameter does NOT change the HTML server-side.
Instead, all situation-specific tables are embedded in the HTML with different IDs.
We extract tables by their specific IDs (e.g., tbDEToiall, tbDEToi5v5, etc.).
"""
import argparse
import logging
import os
import re
from io import StringIO
from pathlib import Path
from typing import Optional, Dict, Any, List

import pandas as pd
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlencode

logger = logging.getLogger(__name__)

# Debug mode flag (can be set via DEBUG_NST env var)
DEBUG_MODE = os.getenv('DEBUG_NST', '0') == '1'

BASE_URL = "https://www.naturalstattrick.com/game.php"
GAMES_URL = "https://www.naturalstattrick.com/games.php"


def _get_team_abbrevs_from_html(html: str, game_id: Optional[int] = None) -> List[str]:
    """
    Extract team abbreviations from NST game page HTML.
    NST tables are prefixed with team abbreviations like tbDET, tbNSH, tbSJ (San Jose uses 2 letters), etc.
    
    Args:
        html: HTML content from NST game page
        game_id: Optional game ID for logging
    
    Returns:
        List of team abbreviations found (e.g., ['DET', 'NSH', 'SJ'])
    """
    soup = BeautifulSoup(html, 'html.parser')
    teams = set()
    all_table_ids = []
    
    # Find all table IDs that match pattern tb[TEAM]...
    # Note: Most teams use 3 letters (tbDET, tbNSH), but San Jose uses 2 letters (tbSJ)
    # Pattern matches: tb followed by 2-3 uppercase letters, then 'oi' (on-ice) or 'st' (individual stats)
    for table in soup.find_all('table', id=True):
        table_id = table.get('id', '')
        all_table_ids.append(table_id)
        # Match 2-3 letter team codes: tbSJ, tbWSH, tbDET, etc.
        match = re.match(r'^tb([A-Z]{2,3})[oi]', table_id)
        if match:
            teams.add(match.group(1))
    
    # Enhanced logging for debug mode or specific games
    if DEBUG_MODE or (game_id and game_id == 20425):
        logger.info(f"[_get_team_abbrevs_from_html] Found {len(all_table_ids)} total tables with IDs")
        # Log all table IDs matching the on-ice pattern (2-3 letter teams)
        on_ice_table_ids = [tid for tid in all_table_ids if re.match(r'^tb[A-Z]{2,3}oi', tid)]
        logger.info(f"[_get_team_abbrevs_from_html] Team table IDs found: {sorted(on_ice_table_ids)}")
        logger.info(f"[_get_team_abbrevs_from_html] Team abbreviations detected: {sorted(list(teams))}")
    
    return sorted(list(teams))


def _extract_situation_table_ids(situation: Optional[str]) -> List[str]:
    """
    Map situation name to NST table ID patterns.
    
    NST uses table IDs like:
    - tbDEToiall (All Situations)
    - tbDEToiev (Even Strength)  
    - tbDEToi5v5 (5v5)
    - tbDEToipp (Power Play)
    - tbDEToipk (Penalty Kill)
    
    Returns:
        List of situation suffixes to match (e.g., ['all'] or ['ev', '5v5'])
    """
    if not situation or situation.lower() in ('all', 'none', ''):
        return ['all']
    
    sit_lower = situation.lower()
    
    if sit_lower == '5v5':
        return ['5v5', 'ev']  # Try both - NST may use either
    elif sit_lower == 'pp':
        return ['pp']
    elif sit_lower == 'pk':
        return ['pk']
    elif sit_lower == 'ev':
        return ['ev', '5v5']
    else:
        logger.warning(f"Unknown situation '{situation}', defaulting to 'all'")
        return ['all']


def scrape_game_players(game_id: int, season: Optional[str] = None, situation: Optional[str] = None, save_html: bool = False) -> Optional[pd.DataFrame]:
    """
    Scrape player stats for a specific game from NST.
    
    IMPORTANT: NST's sit= parameter does NOT change server-rendered HTML.
    Instead, all situation tables are embedded in the HTML with IDs like:
    - tbDEToiall, tbNSHoiall (All Situations)
    - tbDEToi5v5, tbNSHoi5v5 (5v5)
    - tbDEToipp, tbNSHoipp (Power Play)
    - tbDEToipk, tbNSHoipk (Penalty Kill)
    
    We extract the correct table(s) by ID pattern matching.
    
    Args:
        game_id: NST game number (e.g., 20361)
        season: Season in format YYYYMM (e.g., "20252026"). If None, will try to infer.
        situation: Strength situation - None/"all" for All Situations, "5v5", "pp", "pk", "ev"
        save_html: If True, save HTML to debug/game_{game_id}_{situation}.html
    
    Returns:
        DataFrame with player stats for the specified situation (both teams combined), or None if error
    """
    # NST requires season parameter
    if not season:
        from datetime import datetime
        now = datetime.now()
        if now.month >= 9:
            season = f"{now.year}{now.year + 1}"
        else:
            season = f"{now.year - 1}{now.year}"
    
    # Fetch HTML (sit= parameter doesn't matter, but we include it for consistency)
    url = f"{BASE_URL}?season={season}&game={game_id}"
    if situation and situation.lower() not in ('all', 'none', ''):
        url += f"&sit={situation}"
    
    sit_label = situation or "All Situations"
    logger.info(f"Fetching game {game_id} (season {season}, situation={sit_label}) from {url}")
    
    try:
        # Fetch raw HTML
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        html = response.text
        
        # Save HTML if requested
        if save_html:
            debug_dir = Path('debug')
            debug_dir.mkdir(exist_ok=True)
            sit_label_file = (situation or 'ALL').lower().replace(' ', '_')
            html_file = debug_dir / f"game_{game_id}_{sit_label_file}.html"
            html_file.write_text(html, encoding='utf-8')
            logger.info(f"[DEBUG] Saved HTML to {html_file}")
        
        # Parse HTML
        soup = BeautifulSoup(html, 'html.parser')
        
        # Find team abbreviations from table IDs (with enhanced logging)
        teams = _get_team_abbrevs_from_html(html, game_id=game_id)
        if not teams:
            logger.warning(f"No team tables found in HTML for game {game_id}")
            if DEBUG_MODE or game_id == 20425:
                # Log all table IDs for debugging
                all_tables = soup.find_all('table', id=True)
                all_ids = [t.get('id', '') for t in all_tables]
                logger.error(f"[DEBUG] All table IDs in HTML: {all_ids[:20]}...")  # First 20
            return None
        
        is_debug = DEBUG_MODE or (game_id == 20425)
        if is_debug:
            logger.info(f"[DEBUG] Found {len(teams)} team(s) in HTML for game {game_id}: {teams}")
        else:
            logger.debug(f"Found teams in HTML: {teams}")
        
        # Get situation suffixes to match
        sit_suffixes = _extract_situation_table_ids(situation)
        
        if is_debug:
            logger.info(f"[DEBUG] Looking for tables with situation suffixes: {sit_suffixes}")
        
        # Extract tables for each team and situation combination
        all_dfs = []
        team_tables_found = {}  # Track which teams we found tables for
        
        for team in teams:
            team_found_table = False
            for sit_suffix in sit_suffixes:
                # NST table ID patterns:
                # On-ice stats: tb{TEAM}oi{SIT} (e.g., tbDALoiall)
                # Individual stats: tb{TEAM}st{SIT} (e.g., tbDALstall) - contains ixG
                on_ice_table_id = f"tb{team}oi{sit_suffix}"
                individual_table_id = f"tb{team}st{sit_suffix}"
                
                if is_debug:
                    logger.info(f"[DEBUG] Checking for table ID: {on_ice_table_id}")
                
                on_ice_table = soup.find('table', id=on_ice_table_id)
                
                if on_ice_table:
                    try:
                        # Validate this is a skater table (not goalie or summary)
                        # Check if it has Player column and typical skater stats
                        table_text = on_ice_table.get_text()
                        has_player_col = 'Player' in table_text or any('Player' in str(h.get_text()) for h in on_ice_table.find_all(['th', 'td'], limit=20))
                        
                        if not has_player_col:
                            if is_debug:
                                logger.warning(f"[DEBUG] Table {on_ice_table_id} found but doesn't appear to have Player column, skipping")
                            continue
                        
                        # Parse on-ice stats table
                        df = pd.read_html(StringIO(str(on_ice_table)), flavor='bs4')[0]
                        
                        # Additional validation: ensure this is a skater table
                        if len(df) == 0 or 'Player' not in df.columns:
                            if is_debug:
                                logger.warning(f"[DEBUG] Table {on_ice_table_id} parsed but has no Player column, skipping")
                            continue
                        
                        # Check for typical skater stat columns (CF, CA, or TOI)
                        has_skater_stats = any(col in df.columns for col in ['CF', 'CA', 'TOI', 'Corsi For', 'Corsi Against'])
                        if not has_skater_stats:
                            if is_debug:
                                logger.warning(f"[DEBUG] Table {on_ice_table_id} doesn't have typical skater stats (CF/CA/TOI), might be goalie table, skipping")
                            continue
                        
                        # Add team identifier column
                        df['team'] = team
                        
                        # Try to merge individual stats (ixG, iCF, etc.) from individual stats table
                        individual_table = soup.find('table', id=individual_table_id)
                        if individual_table and len(df) > 0 and 'Player' in df.columns:
                            try:
                                df_ind = pd.read_html(StringIO(str(individual_table)), flavor='bs4')[0]
                                # Merge individual stats columns (ixG, iCF, iSCF, iHDCF) into on-ice dataframe
                                if 'Player' in df_ind.columns:
                                    # Select only individual stat columns to merge
                                    ind_cols_to_merge = ['Player']
                                    for col in ['ixG', 'iCF', 'iSCF', 'iHDCF']:
                                        if col in df_ind.columns:
                                            ind_cols_to_merge.append(col)
                                    
                                    # Merge on Player name
                                    df = df.merge(
                                        df_ind[ind_cols_to_merge],
                                        on='Player',
                                        how='left'
                                    )
                                    if is_debug:
                                        logger.info(f"[DEBUG] Merged individual stats from {individual_table_id} into {on_ice_table_id}")
                                    else:
                                        logger.debug(f"Merged individual stats from {individual_table_id} into {on_ice_table_id}")
                            except Exception as e:
                                if is_debug:
                                    logger.warning(f"[DEBUG] Could not merge individual stats from {individual_table_id}: {e}")
                                else:
                                    logger.debug(f"Could not merge individual stats from {individual_table_id}: {e}")
                                # Continue with just on-ice stats
                        
                        if len(df) > 0 and 'Player' in df.columns:
                            all_dfs.append(df)
                            team_tables_found[team] = len(df)
                            if is_debug:
                                logger.info(f"[DEBUG] ✓ Extracted table {on_ice_table_id}: {len(df)} rows for team {team}")
                            else:
                                logger.debug(f"Extracted table {on_ice_table_id}: {len(df)} rows")
                            team_found_table = True
                            break  # Found a table for this team, no need to try other suffixes
                    except Exception as e:
                        if is_debug:
                            logger.error(f"[DEBUG] Error parsing table {on_ice_table_id}: {e}", exc_info=True)
                        else:
                            logger.debug(f"Error parsing table {on_ice_table_id}: {e}")
                        continue
            
            if not team_found_table and is_debug:
                logger.warning(f"[DEBUG] ⚠️  No table found for team {team} with situation suffixes {sit_suffixes}")
        
        if is_debug:
            logger.info(f"[DEBUG] Found tables for {len(team_tables_found)} team(s): {team_tables_found}")
            logger.info(f"[DEBUG] Total DataFrames to concatenate: {len(all_dfs)}")
        
        if not all_dfs:
            logger.warning(f"No player stats tables found for game {game_id}, situation={sit_label}")
            return None
        
        # Combine all team tables into one DataFrame
        if len(all_dfs) == 1:
            df = all_dfs[0]
        else:
            df = pd.concat(all_dfs, ignore_index=True)
        
        # Clean column names
        df.columns = [str(col).strip() for col in df.columns]
        
        # Log team distribution if team column exists
        if 'team' in df.columns:
            team_counts = df['team'].value_counts().to_dict()
            logger.info(f"Scraped {len(df)} players for game {game_id}, situation={sit_label} (from {len(all_dfs)} team table(s))")
            logger.info(f"Team distribution: {team_counts}")
        else:
            logger.info(f"Scraped {len(df)} players for game {game_id}, situation={sit_label} (from {len(all_dfs)} team table(s))")
        
        return df
        
    except Exception as e:
        logger.error(f"Error scraping game {game_id}, situation={sit_label}: {e}", exc_info=True)
        return None


def scrape_game_teams(game_id: int) -> Optional[pd.DataFrame]:
    """
    Scrape team stats for a specific game from NST.
    
    Args:
        game_id: NHL game ID
    
    Returns:
        DataFrame with team stats or None if error
    """
    params = {
        "game": game_id,
        "view": "team"
    }
    
    url = f"{BASE_URL}?{urlencode(params)}"
    
    try:
        tables = pd.read_html(url)
        if not tables:
            return None
        
        df = tables[0]
        df.columns = [str(col).strip() for col in df.columns]
        return df
        
    except Exception as e:
        logger.error(f"Error scraping team stats for game {game_id}: {e}", exc_info=True)
        return None


def scrape_games_for_date(date: str) -> list[dict[str, Any]]:
    """
    Scrape games list from Natural Stat Trick games page for a specific date.
    
    Args:
        date: Date in YYYY-MM-DD format
    
    Returns:
        List of game dictionaries with keys:
        - gamePk: int - NST game number
        - season: str - NST season (e.g., "20252026")
        - date: str - Game date (ISO format)
        - home_team: str - Home team abbreviation
        - away_team: str - Away team abbreviation
        - home_score: int - Home team score
        - away_score: int - Away team score
        - status: str - Game status (e.g., "Final", "Live", "Preview")
    """
    try:
        response = requests.get(GAMES_URL, timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        games = []
        seen_game_ids = set()  # Track games we've already added
        
        # Team name patterns to abbreviation mapping (including partial names)
        team_patterns = [
            (r"Blue Jackets|Columbus", "CBJ"),
            (r"Red Wings|Detroit", "DET"),
            (r"Blues|St\.?\s*Louis", "STL"),
            (r"Islanders|New York Islanders", "NYI"),
            (r"Maple Leafs|Toronto", "TOR"),
            (r"Canadiens|Montreal", "MTL"),
            (r"Oilers|Edmonton", "EDM"),
            (r"Panthers|Florida", "FLA"),
            (r"Devils|New Jersey", "NJD"),
            (r"Flyers|Philadelphia", "PHI"),
            (r"Kraken|Seattle", "SEA"),
            (r"Penguins|Pittsburgh", "PIT"),
            (r"Lightning|Tampa Bay|Tampa", "TBL"),
            (r"Capitals|Washington", "WSH"),
            (r"Senators|Ottawa", "OTT"),
            (r"Sharks|San Jose", "SJS"),
            (r"Avalanche|Colorado", "COL"),
            (r"Predators|Nashville", "NSH"),
            (r"Rangers|New York Rangers", "NYR"),
            (r"Mammoth|Utah", "UTA"),
            (r"Ducks|Anaheim", "ANA"),
            (r"Coyotes|Arizona", "ARI"),
            (r"Bruins|Boston", "BOS"),
            (r"Sabres|Buffalo", "BUF"),
            (r"Flames|Calgary", "CGY"),
            (r"Hurricanes|Carolina", "CAR"),
            (r"Blackhawks|Chicago", "CHI"),
            (r"Stars|Dallas", "DAL"),
            (r"Kings|Los Angeles|L\.A", "LAK"),
            (r"Wild|Minnesota", "MIN"),
            (r"Canucks|Vancouver", "VAN"),
            (r"Golden Knights|Vegas", "VGK"),
            (r"Jets|Winnipeg", "WPG"),
        ]
        
        # Find all table rows that contain game links
        for row in soup.find_all('tr'):
            row_text = row.get_text()
            
            # Check if this row contains our target date
            if date not in row_text:
                continue
            
            # Find game links in this row
            game_links = row.find_all('a', href=re.compile(r'game\.php\?.*game=\d+'))
            if not game_links:
                continue
            
            # Extract game info from first link (they all point to same game)
            href = game_links[0].get('href', '')
            season_match = re.search(r'season=(\d+)', href)
            game_num_match = re.search(r'game=(\d+)', href)
            
            if not season_match or not game_num_match:
                continue
            
            season = season_match.group(1)
            game_num = int(game_num_match.group(1))
            
            # Skip if we've already processed this game
            if game_num in seen_game_ids:
                continue
            seen_game_ids.add(game_num)
            
            # Extract game info from row text
            # Pattern: "2025-11-22 - Blue Jackets 3, Red Wings 4"
            # Or: "2025-11-22 - Team1 @ Team2"
            game_match = re.search(rf'{date}\s*-\s*([^,]+?)\s+(\d+),\s+([^,]+?)\s+(\d+)', row_text)
            
            home_team = None
            away_team = None
            home_score = None
            away_score = None
            status = "Preview"
            
            if game_match:
                # Final game with scores
                team1_name = game_match.group(1).strip()
                score1 = int(game_match.group(2))
                team2_name = game_match.group(3).strip()
                score2 = int(game_match.group(4))
                
                # In NST: "Away Team Score, Home Team Score"
                away_team = team1_name
                away_score = score1
                home_team = team2_name
                home_score = score2
                status = "Final"
            else:
                # Scheduled game - look for "@" or "at"
                scheduled_match = re.search(rf'{date}\s*-\s*([^@]+?)\s+@\s+([^\s]+)', row_text)
                if scheduled_match:
                    away_team = scheduled_match.group(1).strip()
                    home_team = scheduled_match.group(2).strip()
                    home_score = 0
                    away_score = 0
                    status = "Preview"
            
            if not home_team or not away_team:
                continue
            
            # Convert team names to abbreviations using patterns
            def get_abbrev(team_name):
                for pattern, abbrev in team_patterns:
                    if re.search(pattern, team_name, re.IGNORECASE):
                        return abbrev
                # Fallback: use first 3 letters
                return team_name[:3].upper() if len(team_name) >= 3 else team_name.upper()
            
            home_abbrev = get_abbrev(home_team)
            away_abbrev = get_abbrev(away_team)
            
            game_info = {
                "gamePk": game_num,  # NST game number
                "season": season,  # NST season
                "date": date,
                "home_team": home_abbrev,
                "away_team": away_abbrev,
                "home_score": home_score if home_score is not None else 0,
                "away_score": away_score if away_score is not None else 0,
                "status": status,
            }
            games.append(game_info)
        
        logger.info(f"Scraped {len(games)} games for {date} from NST")
        return games
        
    except requests.RequestException as e:
        logger.error(f"Error fetching games from NST: {e}")
        return []
    except Exception as e:
        logger.error(f"Error scraping games from NST: {e}", exc_info=True)
        return []


def scrape_game_players_by_situations(game_id: int, season: Optional[str] = None, save_html: bool = False) -> Dict[str, pd.DataFrame]:
    """
    Scrape player stats for all strength situations for a specific game.
    
    Fetches data for:
    - ALL: All Situations
    - EV5v5: Even Strength 5v5
    - PP: Power Play
    - PK: Penalty Kill
    
    IMPORTANT: Each situation extracts different tables from the same HTML page
    using table IDs (e.g., tbDEToiall, tbDEToi5v5, etc.)
    
    Test case: game_id=20361 (Red Wings vs Predators)
    
    Args:
        game_id: NST game number (e.g., 20361)
        season: Season in format YYYYMM (e.g., "20252026"). If None, will try to infer.
    
    Returns:
        Dictionary mapping situation name to DataFrame:
        {
            'ALL': DataFrame with All Situations stats,
            'EV5v5': DataFrame with 5v5 stats,
            'PP': DataFrame with Power Play stats,
            'PK': DataFrame with Penalty Kill stats
        }
        Missing situations will have empty DataFrames.
    """
    situations = {
        'ALL': None,      # All Situations
        'EV5v5': '5v5',  # Even Strength 5v5
        'PP': 'pp',      # Power Play
        'PK': 'pk',      # Penalty Kill
    }
    
    results: Dict[str, pd.DataFrame] = {}
    sample_data = {}  # For verification
    
    for sit_name, sit_param in situations.items():
        df = scrape_game_players(game_id, season, sit_param, save_html=save_html)
        results[sit_name] = df if df is not None else pd.DataFrame()
        
        # VERIFICATION: Store sample row for comparison
        if df is not None and len(df) > 0 and 'Player' in df.columns:
            # For game 20361, check Lucas Raymond
            if game_id == 20361:
                raymond = df[df['Player'].str.contains('Raymond', case=False, na=False)]
                if len(raymond) > 0:
                    row = raymond.iloc[0]
                    sample_data[sit_name] = {
                        'rows': len(df),
                        'toi': row.get('TOI', None),
                        'cf': row.get('CF', None),
                        'ca': row.get('CA', None),
                        'xgf': row.get('xGF', None) if 'xGF' in df.columns else None,
                    }
        
        logger.info(f"Scraped {sit_name} for game {game_id}: {len(df) if df is not None else 0} rows")
    
    # VERIFICATION: Check if situations have different data
    if len(sample_data) > 1:
        all_identical = True
        first_sit = list(sample_data.keys())[0]
        first_sample = sample_data[first_sit]
        
        for sit, sample in sample_data.items():
            if sit != first_sit:
                if (sample.get('toi') != first_sample.get('toi') or
                    sample.get('cf') != first_sample.get('cf')):
                    all_identical = False
                    break
        
        if all_identical:
            logger.warning(
                f"⚠️  WARNING: All situations for game {game_id} have identical sample data! "
                f"This suggests the scraper may not be extracting situation-specific tables correctly."
            )
            logger.warning(f"Sample data: {sample_data}")
        else:
            logger.info(f"✓ Verified: Different situations have different data for game {game_id}")
            logger.debug(f"Sample data comparison: {sample_data}")
    
    return results


def main():
    """CLI entry point for debugging and testing NST scraper."""
    parser = argparse.ArgumentParser(description='Scrape NST game data')
    parser.add_argument('game_id', type=int, help='NST game ID (e.g., 20425)')
    parser.add_argument('--season', type=str, help='Season in format YYYYMM (e.g., 20252026)')
    parser.add_argument('--save-html', action='store_true', help='Save HTML files to debug/ directory')
    parser.add_argument('--situation', type=str, choices=['ALL', '5v5', 'EV5v5', 'PP', 'PK'], 
                       help='Specific situation to scrape (default: all situations)')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    
    args = parser.parse_args()
    
    # Setup logging
    log_level = logging.DEBUG if args.debug else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Enable debug mode globally if requested
    global DEBUG_MODE
    if args.debug:
        DEBUG_MODE = True
        os.environ['DEBUG_NST'] = '1'
    
    game_id = args.game_id
    season = args.season or None
    
    if args.situation:
        # Scrape single situation
        sit_map = {'ALL': None, 'EV5v5': '5v5', '5v5': '5v5', 'PP': 'pp', 'PK': 'pk'}
        sit_param = sit_map.get(args.situation)
        df = scrape_game_players(game_id, season, sit_param, save_html=args.save_html)
        
        if df is not None:
            print(f"\n✓ Successfully scraped {len(df)} players for game {game_id}, situation={args.situation}")
            if 'team' in df.columns:
                print(f"\nTeam distribution:")
                print(df['team'].value_counts())
            print(f"\nFirst 10 rows:")
            print(df[['Player', 'Position', 'team']].head(10) if 'Position' in df.columns and 'team' in df.columns 
                  else df[['Player', 'team']].head(10) if 'team' in df.columns 
                  else df.head(10))
        else:
            print(f"\n✗ Failed to scrape game {game_id}, situation={args.situation}")
    else:
        # Scrape all situations
        results = scrape_game_players_by_situations(game_id, season, save_html=args.save_html)
        
        print(f"\n✓ Scraped all situations for game {game_id}")
        for sit_name, df in results.items():
            if df is not None and len(df) > 0:
                print(f"\n{sit_name}: {len(df)} players")
                if 'team' in df.columns:
                    print(f"  Team distribution: {df['team'].value_counts().to_dict()}")
                    print(f"  Sample players:")
                    sample_cols = ['Player', 'team']
                    if 'Position' in df.columns:
                        sample_cols.insert(1, 'Position')
                    print(df[sample_cols].head(10))
            else:
                print(f"\n{sit_name}: No data")


if __name__ == '__main__':
    main()

