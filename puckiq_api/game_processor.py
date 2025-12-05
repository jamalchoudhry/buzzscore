import logging
from typing import Optional
import pandas as pd
from datetime import datetime, timedelta
import requests

from nst_game_scraper import scrape_game_players, scrape_game_players_by_situations
from pipeline.schedule import get_games_for_date
from pipeline.ratings import add_game_ratings
from pipeline.espn_boxscore import get_espn_player_team_mapping

from .config import OUT_DIR, position_sort_key
from .cache import get_cached_game, set_cached_game
from pathlib import Path

logger = logging.getLogger(__name__)

# Scrape counter for monitoring
_nst_scrape_count: dict[int, int] = {}

# NST Stat Column Mappings - pyhockey-style explicit mappings
NST_STAT_COLUMNS = {
    # On-ice stats (team context)
    'on_ice': {
        'CF': ['CF', 'Corsi_For', 'CorsiFor', 'CF_All'],
        'CA': ['CA', 'Corsi_Against', 'CorsiAgainst', 'CA_All'],
        'FF': ['FF', 'Fenwick_For', 'FenwickFor', 'FF_All'],
        'FA': ['FA', 'Fenwick_Against', 'FenwickAgainst', 'FA_All'],
        'SF': ['SF', 'Shots_For', 'ShotsFor', 'SF_All'],
        'SA': ['SA', 'Shots_Against', 'ShotsAgainst', 'SA_All'],
        'GF': ['GF', 'Goals_For', 'GoalsFor', 'GF_All'],
        'GA': ['GA', 'Goals_Against', 'GoalsAgainst', 'GA_All'],
        'xGF': ['xGF', 'xG_For', 'xGoals_For', 'xGF_All'],
        'xGA': ['xGA', 'xG_Against', 'xGoals_Against', 'xGA_All'],
        'SCF': ['SCF', 'Scoring_Chances_For', 'SC_For'],
        'SCA': ['SCA', 'Scoring_Chances_Against', 'SC_Against'],
        'HDCF': ['HDCF', 'High_Danger_CF', 'HD_CF', 'HighDanger_CF'],
        'HDCA': ['HDCA', 'High_Danger_CA', 'HD_CA', 'HighDanger_CA'],
    },
    # Individual stats
    'individual': {
        'iCF': ['iCF', 'Individual_CF', 'iCorsi', 'iCF_All'],
        'iFF': ['iFF', 'Individual_FF', 'iFenwick', 'iFF_All'],
        'iSF': ['iSF', 'Individual_SF', 'iShots', 'iSF_All'],
        'iSCF': ['iSCF', 'Individual_SCF', 'iSC', 'iSCF_All'],
        'iHDCF': ['iHDCF', 'Individual_HDCF', 'iHD_CF', 'iHDCF_All'],
        'Shots': ['Shots', 'S', 'SOG', 'Shots_On_Goal'],
        'Goals': ['Goals', 'G', 'G_All'],
        'Assists': ['Assists', 'A', 'A_All'],
        'Points': ['Points', 'P', 'PTS', 'P_All'],
    },
    # Percentage stats
    'percentages': {
        'CF%': ['CF%', 'CF_Percent', 'CF_Pct', 'Corsi_For_Percent', 'CF%_All'],
        'FF%': ['FF%', 'FF_Percent', 'FF_Pct', 'Fenwick_For_Percent', 'FF%_All'],
        'SF%': ['SF%', 'SF_Percent', 'SF_Pct', 'Shots_For_Percent', 'SF%_All'],
        'GF%': ['GF%', 'GF_Percent', 'GF_Pct', 'Goals_For_Percent', 'GF%_All'],
        'xGF%': ['xGF%', 'xGF_Percent', 'xGF_Pct', 'xG_For_Percent', 'xGF%_All'],
        'SCF%': ['SCF%', 'SCF_Percent', 'SCF_Pct', 'SC_For_Percent'],
        'HDCF%': ['HDCF%', 'HDCF_Percent', 'HDCF_Pct', 'HD_CF_Percent'],
    },
    # Time on ice
    'toi': {
        'TOI': ['TOI', 'Time_On_Ice', 'TOI_All', 'TOI_5v5', 'TOI_All_Situations'],
    }
}

# Create reverse mapping: alias -> canonical name
STAT_ALIASES = {}
for stat_type, stats in NST_STAT_COLUMNS.items():
    for canonical, aliases in stats.items():
        for alias in aliases:
            STAT_ALIASES[alias.upper()] = canonical


def get_raw_csv_path(game_id: int, situation: Optional[str] = None) -> Path:
    """
    Get path to raw NST data CSV for a game.
    
    The raw CSV contains ONLY NST scraped data (no ESPN mapping).
    It is the exact DataFrame from scrape_game_players() with metadata added.
    
    Schema Philosophy:
    - This is the single source of truth for NST data
    - Contains everything needed to rebuild ratings without re-scraping
    - One row per player per game per strength situation
    - All columns from NST are preserved (extra columns don't hurt)
    
    Required/Must-Have Columns:
    - game_id: NST game number (added if not present)
    - season: Season in YYYYMM format (added if not present)
    - player: Full name as NST shows it
    - team_raw: Team name/abbrev as NST provides it (mapped from "Team" if needed)
    - position: NST position (F, C, RW, LW, D, G)
    - situation: Strength situation (ALL, EV5v5, PP, PK) - added during scraping
    - TOI: Time on ice
    
    On-Ice Stats (Team Context):
    - CF, CA, CF%, FF, FA, FF%, SF, SA, SF%, GF, GA, GF%
    - xGF, xGA, xGF%, SCF, SCA, SCF%, HDCF, HDCA, HDCF%
    
    Individual Stats (if available from NST):
    - Goals, Assists, Points, Shots, SH%, ixG, iCF, iSCF, iHDCF
    - PIM, Penalties, Giveaways, Takeaways, Hits, Faceoffs, etc.
    
    Note: The raw CSV preserves ALL columns from scrape_game_players().
    Missing columns can't be recovered without re-scraping, so we save everything.
    
    Args:
        game_id: NHL game ID
        situation: Strength situation ('ALL', 'EV5v5', 'PP', 'PK') or None for combined file
    """
    if situation:
        return OUT_DIR / f"game_{game_id}_{situation.lower()}_raw.csv"
    return OUT_DIR / f"game_{game_id}_raw.csv"


def get_players_csv_path(game_id: int) -> Path:
    """Get path to processed players CSV for a game."""
    return OUT_DIR / f"game_{game_id}_players.csv"


def _get_game_info(game_id: int) -> tuple[Optional[dict], Optional[str]]:
    """
    Get game info and date for a game_id.
    
    Returns:
        Tuple of (game_info dict, game_date string)
    """
    game_info = None
    game_date = None
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        
        for date in [today, yesterday]:
            games = get_games_for_date(date)
            for game in games:
                if game["gamePk"] == game_id:
                    game_info = game
                    game_date = game.get("date", date)
                    if "T" in game_date:
                        game_date = game_date[:10]
                    break
            if game_info:
                break
    except Exception as e:
        logger.warning(f"Error getting game info (will continue without it): {e}")
    
    if game_info:
        home_team_abbrev = game_info.get("home_team") or game_info.get("homeAbbrev") or ""
        away_team_abbrev = game_info.get("away_team") or game_info.get("awayAbbrev") or ""
        logger.info(f"Game teams: {away_team_abbrev} @ {home_team_abbrev}")
    else:
        logger.warning(f"Could not get game info for game {game_id}")
    
    return game_info, game_date


def _infer_season() -> str:
    """Infer season from current date."""
    now = datetime.now()
    if now.month >= 9:  # Season starts in September/October
        return f"{now.year}{now.year + 1}"
    else:
        return f"{now.year - 1}{now.year}"


def _fetch_nhl_rosters_for_game(game_id: int) -> dict[str, str]:
    """
    Fetch NHL boxscore for a game and return a mapping:
        player_full_name.lower() -> team_abbreviation (e.g. 'NYI', 'SEA')
    
    If the API fails for any reason, returns {} and the caller can skip filling teams.
    """
    url = f"https://statsapi.web.nhl.com/api/v1/game/{game_id}/boxscore"
    
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        logger.warning(f"[nhl_roster] Failed to fetch NHL boxscore for game_id={game_id}: {e}")
        return {}
    
    mapping: dict[str, str] = {}
    
    try:
        # Handle both new API format (liveData.boxscore.teams) and legacy format (teams)
        teams = data.get("liveData", {}).get("boxscore", {}).get("teams") or data.get("teams")
        
        if not teams:
            logger.warning(f"[nhl_roster] No teams data found in NHL response for game_id={game_id}")
            return {}
        
        for side in ("home", "away"):
            team_info = teams.get(side, {}).get("team", {})
            team_abbrev = team_info.get("abbreviation") or team_info.get("abbrev") or team_info.get("name") or ""
            team_abbrev = str(team_abbrev).strip().upper()
            
            players = teams.get(side, {}).get("players", {})
            
            for p in players.values():
                person = p.get("person", {})
                full_name = str(person.get("fullName", "")).strip()
                if not full_name:
                    continue
                key = full_name.lower()
                if team_abbrev:
                    mapping[key] = team_abbrev
    except Exception as e:
        logger.warning(f"[nhl_roster] Error parsing NHL boxscore schema for game_id={game_id}: {e}")
        return {}
    
    logger.info(f"[nhl_roster] Fetched {len(mapping)} player-team mappings for game_id={game_id}")
    return mapping


def _ensure_team_column(df: pd.DataFrame, game_id: int) -> pd.DataFrame:
    """
    Ensure the NST DataFrame has a 'Team' column with team abbreviations.
    
    Priority:
    1) If 'Team' already exists, just normalize (strip + upper) and return.
    2) Otherwise, try to infer from NHL rosters (by player full name).
    3) If mapping fails, leave 'Team' missing and let downstream default to 'UNK'.
    """
    df = df.copy()
    
    # Case 1: Team column already present
    team_candidates = [c for c in df.columns if str(c).lower() == "team"]
    if team_candidates:
        team_col = team_candidates[0]
        df[team_col] = df[team_col].astype(str).str.strip().str.upper()
        # Optionally rename to exactly 'Team'
        if team_col != "Team":
            df.rename(columns={team_col: "Team"}, inplace=True)
        logger.info(f"[ensure_team_column] Found existing 'Team' column, normalized it for game_id={game_id}")
        return df
    
    # Case 2: No Team column -> use NHL roster mapping
    logger.info(f"[ensure_team_column] No 'Team' column for game_id={game_id}, attempting to infer from NHL rosters...")
    name_col_candidates = [c for c in df.columns if str(c).lower() in ("player", "name", "player_name")]
    if not name_col_candidates:
        logger.warning(f"[ensure_team_column] No recognizable player-name column for game_id={game_id}, cannot infer teams.")
        return df
    
    name_col = name_col_candidates[0]
    roster_map = _fetch_nhl_rosters_for_game(game_id)
    
    if not roster_map:
        logger.warning(f"[ensure_team_column] NHL roster map empty for game_id={game_id}, leaving Team undefined.")
        return df
    
    def map_team_from_name(raw_name: object) -> str:
        if not isinstance(raw_name, str):
            return ""
        key = raw_name.strip().lower()
        return roster_map.get(key, "")
    
    df["Team"] = df[name_col].apply(map_team_from_name)
    # Normalize
    df["Team"] = df["Team"].astype(str).str.strip().str.upper()
    
    matched_count = (df["Team"] != "").sum()
    logger.info(f"[ensure_team_column] Matched {matched_count}/{len(df)} players to teams from NHL rosters for game_id={game_id}")
    
    return df


def _flatten_nst_columns(cols) -> list[str]:
    """
    Flatten NST columns that may be:
    - Simple strings (already flat)
    - MultiIndex tuples, e.g. ('TOI', 'TOI')
    - Tuple-like strings, e.g. "('CF', 'CF')" or "('Unnamed: 35_level_0', 'CF')"
    
    The goal is to end up with a single clean column name like 'Player', 'Team', 'TOI', 'CF', etc.
    
    Args:
        cols: Iterable of column names (can be strings, tuples, or tuple strings)
    
    Returns:
        List of flattened column name strings
    """
    import ast
    from typing import Iterable, Hashable
    
    flat: list[str] = []
    
    for col in cols:
        # If it's already a string and doesn't look like a tuple, check if it needs parsing
        if isinstance(col, str):
            col_str = col.strip()
            
            # Check if it's a tuple-like string (starts with '(' and contains quotes or level_)
            is_tuple_string = (
                (col_str.startswith("(") and "'" in col_str) or
                ("level_0" in col_str.lower() or "level_1" in col_str.lower()) or
                ("unnamed" in col_str.lower() and "level_" in col_str.lower())
            )
            
            if not is_tuple_string:
                # Already a clean string column name
                flat.append(col_str)
                continue
            
            # Try to parse as tuple string
            try:
                parsed = ast.literal_eval(col_str)
                if isinstance(parsed, tuple):
                    # Extract meaningful parts, dropping "Unnamed" entries
                    parts = [str(p).strip() for p in parsed 
                            if str(p).strip() and not str(p).strip().lower().startswith("unnamed")]
                    if parts:
                        # Use the last meaningful part (usually the actual stat name)
                        flat.append(parts[-1])
                        continue
                    # If no meaningful parts, try all non-empty parts
                    all_parts = [str(p).strip() for p in parsed if str(p).strip() and str(p).strip().lower() != "nan"]
                    if all_parts:
                        flat.append(all_parts[-1])
                        continue
            except (ValueError, SyntaxError):
                # Not a valid Python literal, try regex extraction
                import re
                matches = re.findall(r"'([^']+)'", col_str)
                meaningful = [m.strip() for m in matches 
                             if m.strip() and not m.strip().lower().startswith("unnamed")]
                if meaningful:
                    flat.append(meaningful[-1])
                    continue
                # Fallback: extract any quoted strings
                if matches:
                    flat.append(matches[-1])
                    continue
            
            # Final fallback: use the string as-is but clean it
            flat.append(col_str.replace("'", "").replace("(", "").replace(")", "").strip())
            continue
        
        # If it's an actual tuple (MultiIndex)
        if isinstance(col, tuple):
            # Drop "Unnamed" parts and get the last meaningful piece
            parts = [str(p).strip() for p in col 
                    if str(p).strip() and not str(p).strip().lower().startswith("unnamed")]
            if parts:
                flat.append(parts[-1])
            else:
                # Fallback to stringified tuple if we really have nothing
                all_parts = [str(p).strip() for p in col if str(p).strip() and str(p).strip().lower() != "nan"]
                if all_parts:
                    flat.append(all_parts[-1])
                else:
                    flat.append("_".join(str(p) for p in col))
            continue
        
        # Fallback: just convert to string
        flat.append(str(col))
    
    return flat


def normalize_column_name(col) -> str:
    """
    Normalize a column name to a CSV-safe, consistent format.
    
    Handles:
    - MultiIndex columns (tuples)
    - String representations of tuples
    - Special characters
    - Duplicate column suffixes
    
    Returns:
        Normalized column name string
    """
    # Use the new flattening helper for single column
    flattened = _flatten_nst_columns([col])
    col_str = flattened[0] if flattened else str(col)
    
    # Clean special characters for CSV safety
    col_str = (col_str.replace("'", "")
               .replace("(", "")
               .replace(")", "")
               .replace(", ", "_")
               .replace(" ", "_")
               .replace(".", "")
               .replace("/", "_")
               .replace("%", "_Percent")
               .replace("-", "_")
               .strip())
    
    # Remove .1, .2 suffixes from duplicate columns (pandas adds these)
    if col_str.endswith('.1') or col_str.endswith('.2'):
        base_name = col_str.rsplit('.', 1)[0]
        col_str = base_name
    
    # Ensure not empty
    if not col_str or col_str == '':
        col_str = "unnamed_col"
    
    return col_str


def get_stat_column(df: pd.DataFrame, stat_name: str) -> Optional[str]:
    """
    Get the actual column name for a stat, handling aliases and variations.
    
    Args:
        df: DataFrame to search
        stat_name: Canonical stat name (e.g., 'CF', 'CF%')
    
    Returns:
        Column name in DataFrame, or None if not found
    """
    # First try exact match (case-insensitive)
    for col in df.columns:
        if str(col).upper() == stat_name.upper():
            return col
    
    # Try canonical name from mapping
    if stat_name.upper() in STAT_ALIASES:
        canonical = STAT_ALIASES[stat_name.upper()]
        # Get aliases for this stat
        for stat_type, stats in NST_STAT_COLUMNS.items():
            if canonical in stats:
                for alias in stats[canonical]:
                    for col in df.columns:
                        if str(col).upper() == alias.upper():
                            return col
    
    # Try partial match (contains stat name)
    stat_upper = stat_name.upper()
    for col in df.columns:
        col_upper = str(col).upper()
        if stat_upper in col_upper or col_upper in stat_upper:
            return col
    
    return None


def clean_nst_raw_csv(raw_df: pd.DataFrame, game_id: Optional[int] = None) -> pd.DataFrame:
    """
    Clean raw NST CSV to produce a uniform, correctly structured table.
    
    Removes:
    - Header-like rows (team names, "Final", "1st", "2nd", etc. in player column)
    - Empty/Unnamed columns
    - Duplicate columns (.1 suffix)
    - Malformed positional columns
    
    Normalizes:
    - Column names (collapse MultiIndex, remove special chars)
    - Player names (lowercase, strip punctuation, unify spaces)
    - TOI to float minutes
    
    Ensures:
    - CF, CA, FF, FA, SF, SA, xGF, xGA, SCF, SCA, HDCF, HDCA exist as numeric
    - Exactly 1 row per NST row that represents either on-ice or individual stats
    - Team column exists (filled from NHL rosters if not present in NST data)
    """
    if raw_df.empty:
        return raw_df
    
    df = raw_df.copy()
    
    # 1. ALWAYS flatten column names first - handles MultiIndex, tuple strings, etc.
    # This ensures consistent flat headers for all CSVs
    flattened_cols = _flatten_nst_columns(df.columns)
    
    # Handle duplicate column names after flattening
    seen_cols = {}
    deduplicated_cols = []
    for i, col in enumerate(flattened_cols):
        # Normalize the flattened name
        col_normalized = normalize_column_name(col)
        
        # Check for duplicates
        if col_normalized in seen_cols:
            counter = seen_cols[col_normalized]
            seen_cols[col_normalized] = counter + 1
            col_normalized = f"{col_normalized}_{counter}"
        else:
            seen_cols[col_normalized] = 1
        
        deduplicated_cols.append(col_normalized)
    
    df.columns = deduplicated_cols
    logger.info(f"Flattened columns: {len(df.columns)} total columns")
    
    # 2. Drop empty/Unnamed columns
    cols_to_drop = []
    for col in df.columns:
        col_str = str(col)
        if col_str.startswith('Unnamed') or col_str == '':
            # Check if column is actually empty
            if df[col].isna().all() or (df[col].astype(str).str.strip() == '').all():
                cols_to_drop.append(col)
    
    df = df.drop(columns=cols_to_drop, errors='ignore')
    
    # 3. Find player column
    player_col = None
    for col in df.columns:
        col_str = str(col).lower()
        if 'player' in col_str and 'unnamed' not in col_str:
            if 'player 2' not in col_str and 'player 3' not in col_str and 'player 1' not in col_str:
                player_col = col
                break
    
    if not player_col:
        # Try first column
        first_col = df.columns[0]
        sample = df[first_col].dropna().head(50).astype(str)
        player_like = [v for v in sample.unique() if v and 
                       v.upper() not in ['SABRES', 'HURRICANES', 'FORWARDS', 'DEFENSE', 'DEFENCE', 'FINAL', 'PERIOD', '1 2 3 FINAL'] and
                       len(v.split()) >= 2 and
                       any(c.isalpha() for c in v)]
        if len(player_like) > 10:
            player_col = first_col
    
    if not player_col:
        logger.warning("Could not find player column, using first column")
        player_col = df.columns[0]
    
    # 4. Remove header-like rows
    skip_keywords = ["FORWARDS", "DEFENSE", "FORWARD", "DEFENCE", "FINAL", "PERIOD", 
                     "STAR", "GOALS", "ASSISTS", "POINTS", "PIM", "TOI", "SHOTS",
                     "1ST", "2ND", "3RD", "1 2 3 FINAL"]
    
    team_names_exact = {"SABRES", "HURRICANES", "BRUINS", "MAPLE LEAFS", "CANADIENS", "SENATORS", 
                        "LIGHTNING", "PANTHERS", "RED WINGS", "BLUE JACKETS", "RANGERS", "ISLANDERS",
                        "DEVILS", "FLYERS", "PENGUINS", "CAPITALS", "BLACKHAWKS", "AVALANCHE", 
                        "STARS", "WILD", "PREDATORS", "BLUES", "JETS", "DUCKS", "KINGS", "SHARKS",
                        "FLAMES", "OILERS", "CANUCKS", "GOLDEN KNIGHTS", "KRAKEN", "COYOTES", "MAMMOTH"}
    
    mask = pd.Series([True] * len(df))
    
    for idx, row in df.iterrows():
        player_name = str(row.get(player_col, "")).strip()
        player_name_upper = player_name.upper().strip()
        
        # Skip header rows
        if any(keyword in player_name_upper for keyword in skip_keywords):
            mask[idx] = False
            continue
        
        # Skip team names
        if player_name_upper in team_names_exact:
            mask[idx] = False
            continue
        
        # Skip rows with "1 2 3 Final" pattern
        if "1 2 3" in player_name_upper or "FINAL" in player_name_upper:
            mask[idx] = False
            continue
        
        # Skip rows that are too short or numeric
        name_clean = player_name.replace(".", "").replace("-", "").replace(" ", "").replace(",", "").replace("'", "")
        if name_clean.isdigit() or len(player_name) < 2:
            mask[idx] = False
            continue
    
    df = df[mask].reset_index(drop=True)
    
    # 5. Normalize player names
    if player_col in df.columns:
        df[player_col] = df[player_col].astype(str).str.strip()
        df[player_col] = df[player_col].str.replace('\xa0', ' ').str.replace('\u00a0', ' ')
    
    # 6. Convert TOI to float minutes
    toi_cols = [col for col in df.columns if 'TOI' in str(col).upper() and 'SHOTS' not in str(col).upper() and 'SAVES' not in str(col).upper() and 'PERIOD' not in str(col).upper()]
    for col in toi_cols:
        if col in df.columns:
            def convert_toi(val):
                if pd.isna(val):
                    return None
                if isinstance(val, (int, float)):
                    return float(val)
                if isinstance(val, str) and ':' in val:
                    parts = val.split(':')
                    if len(parts) == 2:
                        try:
                            return float(parts[0]) + (float(parts[1]) / 60.0)
                        except:
                            pass
                try:
                    return float(val)
                except:
                    return None
            
            df[col] = df[col].apply(convert_toi)
    
    # 7. Ensure key stat columns exist as numeric
    stat_cols = ['CF', 'CA', 'FF', 'FA', 'SF', 'SA', 'xGF', 'xGA', 'SCF', 'SCA', 'HDCF', 'HDCA', 'GF', 'GA']
    for col in stat_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    # 8. Preserve situation column if it exists (added by multi-situation scraper)
    situation_present = 'situation' in df.columns
    if situation_present:
        logger.info(f"[clean_nst_raw_csv] Preserving 'situation' column with values: {df['situation'].unique().tolist()}")
    
    # 9. Ensure Team column exists (fill from NHL rosters if needed)
    if game_id is not None:
        df = _ensure_team_column(df, game_id)
    else:
        # Try to extract game_id from DataFrame if it has a game_id column
        if 'game_id' in df.columns:
            game_id_values = df['game_id'].dropna().unique()
            if len(game_id_values) == 1:
                try:
                    game_id_from_df = int(game_id_values[0])
                    df = _ensure_team_column(df, game_id_from_df)
                except (ValueError, TypeError):
                    logger.warning(f"[clean_nst_raw_csv] Could not extract game_id from DataFrame for team mapping")
        else:
            logger.warning(f"[clean_nst_raw_csv] No game_id provided and no game_id column found, skipping team mapping")
    
    # Verify situation column is still present after cleaning
    if situation_present and 'situation' not in df.columns:
        logger.warning(f"[clean_nst_raw_csv] Situation column was lost during cleaning - this should not happen")
    
    logger.info(f"Cleaned raw CSV: {len(df)} rows, {len(df.columns)} columns")
    if situation_present:
        logger.info(f"[clean_nst_raw_csv] Situation distribution: {df['situation'].value_counts().to_dict()}")
    
    return df


def _save_processed_csv(players_df: pd.DataFrame, players_path: Path, game_id: int) -> None:
    """
    Save processed players DataFrame to CSV with only essential columns.
    
    This ensures the processed CSV only contains clean, usable columns
    without malformed MultiIndex columns from raw data.
    """
    # Essential columns that should always be included
    essential_columns = [
        'player', '_player_name', 'team_abbrev', 'team', 'team_full', 
        'position', 'position_raw', 'rating', 'toi', 'TOI', 'is_home',
        'playerId', 'game_id', 'season'
    ]
    
    # Common NST stat columns (case-insensitive patterns)
    stat_patterns = [
        'CF%', 'CF', 'CA', 'FF%', 'FF', 'FA', 'SF%', 'SF', 'SA',
        'GF%', 'GF', 'GA', 'xGF%', 'xGF', 'xGA', 
        'SCF%', 'SCF', 'SCA', 'HDCF%', 'HDCF', 'HDCA',
        'PDO', 'ixG', 'iCF', 'iSCF', 'iHDCF'
    ]
    
    # Find available essential columns
    available_essential = [col for col in essential_columns if col in players_df.columns]
    
    # Find stat columns (match patterns case-insensitively)
    # BUT exclude malformed columns (string representations of tuples)
    stat_columns = []
    for col in players_df.columns:
        col_str = str(col)
        # Skip malformed columns (string representations of tuples)
        if col_str.startswith("('") and col_str.endswith("')"):
            continue
        # Skip columns with "Unnamed" in the name (likely malformed)
        if 'Unnamed' in col_str and col_str.count("'") > 2:
            continue
        # Check if it matches stat patterns
        col_upper = col_str.upper()
        if any(pattern.upper() in col_upper for pattern in stat_patterns):
            stat_columns.append(col)
    
    # Combine and remove duplicates while preserving order
    columns_to_save = []
    seen = set()
    for col in available_essential + stat_columns:
        if col not in seen:
            columns_to_save.append(col)
            seen.add(col)
    
    # If we have essential columns, save only those (plus stats)
    # Otherwise, save all columns as fallback
    if available_essential:
        df_to_save = players_df[columns_to_save].copy()
        logger.info(f"[get_game_players] game {game_id}: saving processed CSV with {len(columns_to_save)} essential columns (out of {len(players_df.columns)} total)")
    else:
        # Fallback: save all columns if essential columns not found
        df_to_save = players_df.copy()
        logger.warning(f"[get_game_players] game {game_id}: essential columns not found, saving all {len(players_df.columns)} columns")
    
    df_to_save.to_csv(players_path, index=False)


def build_clean_player_csv(raw_df: pd.DataFrame, espn_df: pd.DataFrame, game_id: int, game_info: Optional[dict] = None) -> pd.DataFrame:
    """
    Build clean processed CSV with consistent schema.
    
    Output columns MUST include:
    ['player', 'team', 'team_abbrev', 'position', 'TOI',
     'CF','CA','FF','FA','SF','SA','xGF','xGA',
     'SCF','SCA','HDCF','HDCA', 'GF','GA',
     'iCF','iSCF','Shots','Goals','Assists','Points', 
     ... include all NST individual stats ...]
    """
    # Find player column
    player_col = _find_player_column(raw_df)
    if not player_col:
        raise ValueError("Could not find Player column in raw data")
    
    # Process player rows (selects correct on-ice vs individual)
    players_dict = _process_player_rows(raw_df, player_col)
    
    if not players_dict:
        logger.warning("No players found after processing")
        return pd.DataFrame()
    
    # Convert dict to DataFrame
    players_list = []
    for player_key, player_data in players_dict.items():
        players_list.append(player_data)
    
    players_df = pd.DataFrame(players_list)
    
    if players_df.empty:
        return pd.DataFrame()
    
    # Merge ESPN mapping BEFORE sorting
    players_df = _merge_espn_mapping(players_df, espn_df)
    
    # If ESPN mapping failed, try NHL API boxscore fallback
    if players_df['team_abbrev'].isna().all() or (players_df['team_abbrev'] == '').all():
        logger.info(f"ESPN mapping failed, trying NHL API boxscore fallback for game {game_id}")
        try:
            from puckiq_api.nhl_client import get_client
            client = get_client()
            boxscore = client.get_game_boxscore(game_id, use_cache=True)
            if boxscore:
                home_team = boxscore.get('homeTeam', {}).get('abbrev', '')
                away_team = boxscore.get('awayTeam', {}).get('abbrev', '')
                logger.info(f"Got team info from boxscore: {away_team} @ {home_team}")
                
                if home_team and away_team:
                    # Use game_info if available to override
                    if game_info:
                        home_from_info = game_info.get("home_team") or game_info.get("homeAbbrev") or game_info.get("home_team_abbrev") or home_team
                        away_from_info = game_info.get("away_team") or game_info.get("awayAbbrev") or game_info.get("away_team_abbrev") or away_team
                        home_team = home_from_info
                        away_team = away_from_info
                    
                    # Try to extract team info from raw NST data first
                    team_col = None
                    for col in raw_df.columns:
                        col_str = str(col).lower()
                        if col_str in ['team', 'team name', 'team_name']:
                            team_col = col
                            break
                    
                    if team_col:
                        # Match players to raw data by name to get their team
                        logger.info(f"Using NST Team column ({team_col}) for team assignment")
                        player_col_raw = None
                        for col in raw_df.columns:
                            col_str = str(col).lower()
                            if 'player' in col_str and 'unnamed' not in col_str and col_str != 'player_upper':
                                player_col_raw = col
                                break
                        
                        if player_col_raw:
                            # Create a mapping from player name to team from raw data
                            team_mapping = {}
                            for idx, row in raw_df.iterrows():
                                player_name_raw = str(row.get(player_col_raw, '')).strip()
                                team_val = str(row.get(team_col, '')).strip()
                                if player_name_raw and team_val:
                                    # Normalize player name for matching
                                    player_name_norm = _normalize_player_name(player_name_raw)
                                    if player_name_norm:
                                        # Try to map team value to abbreviation
                                        team_abbrev = _map_team_name_to_abbrev(team_val)
                                        if team_abbrev:
                                            team_mapping[player_name_norm.upper()] = team_abbrev
                            
                            # Apply team mapping to processed players
                            matched_count = 0
                            for idx, row in players_df.iterrows():
                                player_name = str(row.get('player', '')).strip()
                                player_name_norm = _normalize_player_name(player_name)
                                if player_name_norm and player_name_norm.upper() in team_mapping:
                                    team_abbrev = team_mapping[player_name_norm.upper()]
                                    players_df.loc[idx, "team_abbrev"] = team_abbrev
                                    players_df.loc[idx, "team"] = team_abbrev
                                    players_df.loc[idx, "is_home"] = (team_abbrev == home_team)
                                    matched_count += 1
                            
                            if matched_count > 0:
                                logger.info(f"Matched {matched_count}/{len(players_df)} players to teams from NST data")
                                # Fill remaining unmatched players using split heuristic
                                unmatched = players_df[players_df['team_abbrev'].isna() | (players_df['team_abbrev'] == '')]
                                if len(unmatched) > 0:
                                    logger.warning(f"{len(unmatched)} players unmatched, using split heuristic")
                                    # Use split for unmatched only
                                    total_unmatched = len(unmatched)
                                    mid_point = total_unmatched // 2
                                    unmatched_indices = unmatched.index
                                    players_df.loc[unmatched_indices[:mid_point], "team_abbrev"] = away_team
                                    players_df.loc[unmatched_indices[:mid_point], "team"] = away_team
                                    players_df.loc[unmatched_indices[:mid_point], "is_home"] = False
                                    players_df.loc[unmatched_indices[mid_point:], "team_abbrev"] = home_team
                                    players_df.loc[unmatched_indices[mid_point:], "team"] = home_team
                                    players_df.loc[unmatched_indices[mid_point:], "is_home"] = True
                            else:
                                # Fallback to split if no matches
                                logger.warning("No team matches from NST, using split heuristic")
                                total_players = len(players_df)
                                mid_point = total_players // 2
                                players_df.loc[:mid_point-1, "team_abbrev"] = away_team
                                players_df.loc[:mid_point-1, "team"] = away_team
                                players_df.loc[:mid_point-1, "is_home"] = False
                                players_df.loc[mid_point:, "team_abbrev"] = home_team
                                players_df.loc[mid_point:, "team"] = home_team
                                players_df.loc[mid_point:, "is_home"] = True
                        else:
                            # No player column in raw, use split
                            logger.warning("No player column in raw NST data, using split heuristic")
                            total_players = len(players_df)
                            mid_point = total_players // 2
                            players_df.loc[:mid_point-1, "team_abbrev"] = away_team
                            players_df.loc[:mid_point-1, "team"] = away_team
                            players_df.loc[:mid_point-1, "is_home"] = False
                            players_df.loc[mid_point:, "team_abbrev"] = home_team
                            players_df.loc[mid_point:, "team"] = home_team
                            players_df.loc[mid_point:, "is_home"] = True
                    else:
                        # No team column in raw, try NHL API roster matching from play-by-play
                        logger.warning("No Team column in raw NST data, trying NHL API roster matching")
                        try:
                            from puckiq_api.endpoints.helpers.player_roster import fetch_nhl_roster
                            roster_players = fetch_nhl_roster(game_id, client)
                            
                            if roster_players:
                                # Create mapping from player name to team
                                roster_team_map = {}
                                for roster_player in roster_players:
                                    player_name = roster_player.get('name', '').strip().upper()
                                    team_abbrev = roster_player.get('teamAbbrev', '')
                                    if player_name and team_abbrev:
                                        roster_team_map[player_name] = team_abbrev
                                
                                # Match processed players to roster
                                matched_count = 0
                                for idx, row in players_df.iterrows():
                                    player_name = str(row.get('player', '')).strip().upper()
                                    # Try exact match first
                                    if player_name in roster_team_map:
                                        team_abbrev = roster_team_map[player_name]
                                        players_df.loc[idx, "team_abbrev"] = team_abbrev
                                        players_df.loc[idx, "team"] = team_abbrev
                                        players_df.loc[idx, "is_home"] = (team_abbrev == home_team)
                                        matched_count += 1
                                    else:
                                        # Try partial matching (first and last name)
                                        name_parts = player_name.split()
                                        if len(name_parts) >= 2:
                                            first_name = name_parts[0]
                                            last_name = name_parts[-1]
                                            for roster_name, team_abbrev in roster_team_map.items():
                                                if first_name in roster_name and last_name in roster_name:
                                                    players_df.loc[idx, "team_abbrev"] = team_abbrev
                                                    players_df.loc[idx, "team"] = team_abbrev
                                                    players_df.loc[idx, "is_home"] = (team_abbrev == home_team)
                                                    matched_count += 1
                                                    break
                                
                                if matched_count > 0:
                                    logger.info(f"Matched {matched_count}/{len(players_df)} players to teams from NHL roster")
                                    # Fill remaining unmatched players using split heuristic
                                    unmatched = players_df[players_df['team_abbrev'].isna() | (players_df['team_abbrev'] == '')]
                                    if len(unmatched) > 0:
                                        logger.warning(f"{len(unmatched)} players unmatched, using split heuristic")
                                        total_unmatched = len(unmatched)
                                        mid_point = total_unmatched // 2
                                        unmatched_indices = unmatched.index
                                        players_df.loc[unmatched_indices[:mid_point], "team_abbrev"] = away_team
                                        players_df.loc[unmatched_indices[:mid_point], "team"] = away_team
                                        players_df.loc[unmatched_indices[:mid_point], "is_home"] = False
                                        players_df.loc[unmatched_indices[mid_point:], "team_abbrev"] = home_team
                                        players_df.loc[unmatched_indices[mid_point:], "team"] = home_team
                                        players_df.loc[unmatched_indices[mid_point:], "is_home"] = True
                                else:
                                    # Fallback to split if no matches
                                    logger.warning("No roster matches, using split heuristic")
                                    total_players = len(players_df)
                                    mid_point = total_players // 2
                                    players_df.loc[:mid_point-1, "team_abbrev"] = away_team
                                    players_df.loc[:mid_point-1, "team"] = away_team
                                    players_df.loc[:mid_point-1, "is_home"] = False
                                    players_df.loc[mid_point:, "team_abbrev"] = home_team
                                    players_df.loc[mid_point:, "team"] = home_team
                                    players_df.loc[mid_point:, "is_home"] = True
                            else:
                                # No roster data, use split
                                logger.warning("No roster data available, using split heuristic")
                                total_players = len(players_df)
                                mid_point = total_players // 2
                                players_df.loc[:mid_point-1, "team_abbrev"] = away_team
                                players_df.loc[:mid_point-1, "team"] = away_team
                                players_df.loc[:mid_point-1, "is_home"] = False
                                players_df.loc[mid_point:, "team_abbrev"] = home_team
                                players_df.loc[mid_point:, "team"] = home_team
                                players_df.loc[mid_point:, "is_home"] = True
                        except Exception as roster_error:
                            logger.warning(f"Error in roster matching: {roster_error}, using split heuristic")
                            # Final fallback: use split
                            total_players = len(players_df)
                            mid_point = total_players // 2
                            players_df.loc[:mid_point-1, "team_abbrev"] = away_team
                            players_df.loc[:mid_point-1, "team"] = away_team
                            players_df.loc[:mid_point-1, "is_home"] = False
                            players_df.loc[mid_point:, "team_abbrev"] = home_team
                            players_df.loc[mid_point:, "team"] = home_team
                            players_df.loc[mid_point:, "is_home"] = True
                    
                    players_df["team_full"] = ""
        except Exception as boxscore_error:
            logger.warning(f"Could not get team info from boxscore: {boxscore_error}")
    
    # Extract positions
    # First, try to get NHL roster for position mapping (especially goalies)
    roster_position_map = {}
    try:
        from puckiq_api.endpoints.helpers.player_roster import fetch_nhl_roster
        from puckiq_api.nhl_client import get_client
        client = get_client()
        roster_players = fetch_nhl_roster(game_id, client)
        if roster_players:
            for roster_player in roster_players:
                roster_name = roster_player.get('name', '').strip().upper()
                roster_pos = roster_player.get('position', '')
                if roster_name and roster_pos in ['C', 'LW', 'RW', 'F', 'D', 'G']:
                    roster_position_map[roster_name] = roster_pos
            logger.info(f"Loaded {len(roster_position_map)} positions from NHL roster")
    except Exception as roster_error:
        logger.debug(f"Could not load NHL roster for positions: {roster_error}")
    
    positions = []
    position_sources = []  # Track where position came from for debugging
    for idx, row in players_df.iterrows():
        espn_pos = row.get('position_raw') if 'position_raw' in row else None
        player_name = row.get('player', '')
        
        # Debug: log first few extractions
        if idx < 5:
            logger.debug(f"Extracting position for {player_name}, ESPN pos: {espn_pos}")
        
        # Try NHL roster first (especially for goalies)
        player_name_upper = player_name.upper().strip()
        if player_name_upper in roster_position_map:
            pos = roster_position_map[player_name_upper]
            positions.append(pos)
            position_sources.append('NHL')
            if idx < 5:
                logger.debug(f"  -> Position from NHL roster: {pos}")
        else:
            # Try partial match with roster
            name_parts = player_name_upper.split()
            matched = False
            if len(name_parts) >= 2:
                first_name = name_parts[0]
                last_name = name_parts[-1]
                for roster_name, roster_pos in roster_position_map.items():
                    if first_name in roster_name and last_name in roster_name:
                        pos = roster_pos
                        positions.append(pos)
                        position_sources.append('NHL')
                        matched = True
                        if idx < 5:
                            logger.debug(f"  -> Position from NHL roster (partial match): {pos}")
                        break
            
            if not matched:
                pos = extract_position(row, espn_position=espn_pos, nst_df=raw_df)
                positions.append(pos)
        
                # Track source for debugging (only count ESPN if it's not the default 'F')
                if espn_pos and espn_pos != 'F':
                    position_sources.append('ESPN')
                elif pos != 'F':
                    position_sources.append('NST')
                else:
                    position_sources.append('default')
                
                if idx < 5:
                    logger.debug(f"  -> Extracted position: {pos}")
    
    players_df['position'] = positions
    # Set position_raw to match position (preserve extracted positions)
    players_df['position_raw'] = positions
    
    # Log position extraction summary
    pos_counts = pd.Series(positions).value_counts()
    logger.info(f"Position extraction: {pos_counts.to_dict()}")
    source_counts = pd.Series(position_sources).value_counts()
    logger.info(f"Position sources: {source_counts.to_dict()}")
    
    # Ensure TOI column exists
    if 'TOI' not in players_df.columns:
        if '_toi_minutes' in players_df.columns:
            players_df['TOI'] = players_df['_toi_minutes']
        else:
            players_df['TOI'] = 0.0
    
    # Ensure all required stat columns exist
    required_stats = ['CF', 'CA', 'FF', 'FA', 'SF', 'SA', 'xGF', 'xGA', 'SCF', 'SCA', 'HDCF', 'HDCA', 'GF', 'GA']
    for stat in required_stats:
        if stat not in players_df.columns:
            players_df[stat] = 0.0
    
    # Add individual stats if available
    individual_stats = ['iCF', 'iSCF', 'iHDCF', 'Shots', 'Goals', 'Assists', 'Points']
    for stat in individual_stats:
        if stat not in players_df.columns:
            # Try to find similar column names
            found = False
            for col in players_df.columns:
                if stat.lower() in str(col).lower():
                    players_df[stat] = players_df[col]
                    found = True
                    break
            if not found:
                players_df[stat] = 0.0
    
    # Add metadata
    players_df['game_id'] = game_id
    season_val = _infer_season()
    players_df['season'] = season_val
    
    # Ensure is_home column exists
    if 'is_home' not in players_df.columns:
        players_df['is_home'] = False
    
    logger.info(f"Built clean player CSV: {len(players_df)} players")
    
    return players_df


def process_raw_to_players(
    game_id: int, 
    raw_df: pd.DataFrame, 
    game_date: Optional[str] = None, 
    game_info: Optional[dict] = None
) -> pd.DataFrame:
    """
    Process raw NST DataFrame into processed players DataFrame.
    
    This function takes raw NST data and:
    - Cleans raw CSV (removes headers, malformed rows, etc.)
    - Selects correct on-ice vs individual stats per player
    - Extracts positions properly
    - Merges ESPN mapping (gracefully handles failures)
    - Sorts players by team → position → name
    - Validates output
    
    Args:
        game_id: NST game number
        raw_df: Raw DataFrame from NST scrape
        game_date: Optional game date for ESPN mapping
        game_info: Optional game info dict
    
    Returns:
        Processed DataFrame with player data, ESPN mapping, and ratings
    """
    # 1. Clean raw CSV first
    logger.info(f"Cleaning raw NST CSV for game {game_id}")
    cleaned_df = clean_nst_raw_csv(raw_df, game_id=game_id)
    
    if cleaned_df.empty:
        logger.warning(f"No data after cleaning for game {game_id}")
        return pd.DataFrame()
    
    # 2. Get ESPN mapping
    espn_df = pd.DataFrame()
    try:
        if game_date:
            espn_df = get_espn_player_team_mapping(game_id, game_date)
            if not espn_df.empty:
                logger.info(f"Got ESPN mapping: {len(espn_df)} players")
            else:
                logger.warning(f"ESPN mapping returned empty DataFrame for game {game_id}")
    except Exception as e:
        logger.warning(f"Could not get ESPN mapping: {e}")
    
    # 3. Build clean player CSV
    logger.info(f"Building clean player CSV for game {game_id}")
    players_df = build_clean_player_csv(cleaned_df, espn_df, game_id, game_info)
    
    if players_df.empty:
        logger.warning(f"No players after processing for game {game_id}")
        return pd.DataFrame()
    
    # 4. Compute ratings
    try:
        players_df = add_game_ratings(players_df)
    except Exception as e:
        logger.error(f"Error computing ratings: {e}")
        # Continue without ratings
    
    # 5. Sort players: team → position → name
    players_df = _sort_players(players_df, game_info)
    
    # 6. Validate output
    _validate_processed_csv(players_df, game_id)
    
    return players_df


def _validate_processed_csv(players_df: pd.DataFrame, game_id: int) -> None:
    """
    Validate processed CSV output.
    
    Checks:
    - No duplicate players
    - No team rows mixed with players
    - No malformed "1 2 3 Final" columns
    - CF/CA represent on-ice stats only
    - Clean columns without .1, Unnamed, or blank columns
    """
    if players_df.empty:
        logger.warning(f"Processed CSV is empty for game {game_id}")
        return
    
    # Check for duplicate players
    if 'player' in players_df.columns:
        duplicates = players_df[players_df.duplicated(subset=['player'], keep=False)]
        if not duplicates.empty:
            logger.warning(f"Found {len(duplicates)} duplicate players: {duplicates['player'].unique().tolist()}")
    
    # Check for team names in player column
    team_names = {"SABRES", "HURRICANES", "BRUINS", "MAPLE LEAFS", "CANADIENS", "SENATORS", 
                  "LIGHTNING", "PANTHERS", "RED WINGS", "BLUE JACKETS", "RANGERS", "ISLANDERS",
                  "DEVILS", "FLYERS", "PENGUINS", "CAPITALS", "BLACKHAWKS", "AVALANCHE", 
                  "STARS", "WILD", "PREDATORS", "BLUES", "JETS", "DUCKS", "KINGS", "SHARKS",
                  "FLAMES", "OILERS", "CANUCKS", "GOLDEN KNIGHTS", "KRAKEN", "COYOTES", "MAMMOTH"}
    
    if 'player' in players_df.columns:
        team_rows = players_df[players_df['player'].str.upper().isin(team_names)]
        if not team_rows.empty:
            logger.warning(f"Found {len(team_rows)} team rows in player column")
    
    # Check for malformed position columns
    if 'position' in players_df.columns:
        malformed_pos = players_df[players_df['position'].astype(str).str.contains('1 2 3|FINAL', case=False, na=False)]
        if not malformed_pos.empty:
            logger.warning(f"Found {len(malformed_pos)} rows with malformed position: {malformed_pos['position'].unique().tolist()}")
    
    # Check for malformed columns
    malformed_cols = [col for col in players_df.columns if '.1' in str(col) or str(col).startswith('Unnamed') or str(col).strip() == '']
    if malformed_cols:
        logger.warning(f"Found {len(malformed_cols)} malformed columns: {malformed_cols[:5]}")
    
    # Check CF/CA values (should be on-ice stats, so typically > 0 for players with ice time)
    if 'CF' in players_df.columns and 'CA' in players_df.columns:
        low_activity = players_df[(players_df['CF'] + players_df['CA']) <= 2]
        if not low_activity.empty and 'TOI' in players_df.columns:
            # Only warn if they have significant TOI
            low_activity_with_toi = low_activity[low_activity['TOI'] > 5]
            if not low_activity_with_toi.empty:
                logger.warning(f"Found {len(low_activity_with_toi)} players with low CF+CA but significant TOI (might be individual stats instead of on-ice)")
    
    logger.info(f"Validation complete for game {game_id}: {len(players_df)} players")


def process_game_players(game_id: int, season: Optional[str] = None, force: bool = False) -> pd.DataFrame:
    """
    Get processed player data for a game with strict caching.
    
    Caching hierarchy:
    1. In-memory cache (5 min TTL)
    2. Processed CSV (game_{game_id}_players.csv)
    3. Raw CSV (game_{game_id}_raw.csv) - process it
    4. Scrape NST (only if raw CSV doesn't exist)
    
    Args:
        game_id: NST game number
        season: Optional season (YYYYMM format)
        force: If True, ignore caches and re-scrape NST
    
    Returns:
        DataFrame with processed player data
    """
    # 1. In-memory cache (if not forcing)
    if not force:
        cached = get_cached_game(game_id)
        if cached is not None:
            logger.info(f"[get_game_players] game {game_id}: using in-memory cache")
            return cached
    
    raw_path = get_raw_csv_path(game_id)
    players_path = get_players_csv_path(game_id)
    
    # 2. If processed CSV exists and not forcing, use it
    if players_path.exists() and not force:
        try:
            players_df = pd.read_csv(players_path)
            if len(players_df) > 0:
                logger.info(f"[get_game_players] game {game_id}: using cached players CSV ({len(players_df)} players)")
                set_cached_game(game_id, players_df)
                return players_df
        except Exception as e:
            logger.warning(f"[get_game_players] game {game_id}: error reading players CSV: {e}")
    
    # 3. If raw CSV exists, load and process it (no scrape)
    if raw_path.exists() and not force:
        try:
            logger.info(f"[get_game_players] game {game_id}: using cached raw CSV, processing...")
            raw_df = pd.read_csv(raw_path)
            # Get game info for processing
            game_info, game_date = _get_game_info(game_id)
            # Process raw data
            players_df = process_raw_to_players(game_id, raw_df, game_date, game_info)
            # Save processed CSV (only essential columns)
            _save_processed_csv(players_df, players_path, game_id)
            logger.info(f"[get_game_players] game {game_id}: processed and saved players CSV")
            set_cached_game(game_id, players_df)
            return players_df
        except Exception as e:
            logger.error(f"[get_game_players] game {game_id}: error processing raw CSV: {e}", exc_info=True)
            # Fall through to scrape if processing fails
    
    # 4. Only now, scrape NST (if raw CSV doesn't exist or force=True)
    if force:
        logger.info(f"[get_game_players] game {game_id}: force re-scrape requested")
    
    logger.info(f"[get_game_players] game {game_id}: scraping NST (no raw CSV found)")
    
    # Increment scrape counter
    global _nst_scrape_count
    _nst_scrape_count[game_id] = _nst_scrape_count.get(game_id, 0) + 1
    count = _nst_scrape_count[game_id]
    if count > 1:
        logger.warning(f"[get_game_players] game {game_id}: NST scrape #{count} - this should only happen once per game!")
    else:
        logger.info(f"[get_game_players] game {game_id}: NST scrape #1")
    
    try:
        # Convert NHL game ID (10 digits) to NST game ID (last 5 digits)
        # NHL format: YYYYMMDDGG, NST format: MMDDGG
        # Test case: game_id=20361 (Red Wings vs Predators)
        nst_game_id = int(str(game_id)[-5:])
        
        # Fetch data for all strength situations
        # This fetches: ALL, EV5v5, PP, PK
        logger.info(f"[get_game_players] game {game_id}: fetching NST data for all strength situations")
        situation_dfs = scrape_game_players_by_situations(nst_game_id, season=season)
        
        # Combine all situations into one DataFrame with a 'situation' column
        combined_rows = []
        for sit_name, sit_df in situation_dfs.items():
            if sit_df is not None and not sit_df.empty:
                # Add situation column to identify which strength this row represents
                sit_df_copy = sit_df.copy()
                sit_df_copy['situation'] = sit_name
                combined_rows.append(sit_df_copy)
                logger.info(f"[get_game_players] game {game_id}: {sit_name} situation has {len(sit_df)} rows")
        
        if not combined_rows:
            raise ValueError(f"No data scraped from NST for game {game_id} (all situations empty)")
        
        # Combine all situations into one DataFrame
        raw_df_scraped = pd.concat(combined_rows, ignore_index=True)
        logger.info(f"[get_game_players] game {game_id}: combined {len(combined_rows)} situations into {len(raw_df_scraped)} total rows")
        
        # Clean the raw CSV immediately after scraping
        logger.info(f"[get_game_players] game {game_id}: cleaning raw NST data")
        raw_df = clean_nst_raw_csv(raw_df_scraped, game_id=game_id)
        
    except Exception as e:
        logger.error(f"[get_game_players] game {game_id}: NST scraping failed: {e}")
        raise
    
    if raw_df is None or raw_df.empty:
        raise ValueError(f"No player data found for game {game_id}")
    
    # 5. IMMEDIATELY save cleaned raw CSV before any processing
    # Raw CSV: NST data only, no ESPN mapping, but cleaned
    # This is the single source of truth for NST data
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        # Save the cleaned version
        df_to_save = raw_df.copy()
        
        # Add metadata columns if not present
        if 'game_id' not in df_to_save.columns:
            df_to_save.insert(0, 'game_id', game_id)
        elif df_to_save['game_id'].isna().any():
            df_to_save['game_id'] = df_to_save['game_id'].fillna(game_id)
        
        season_val = season or _infer_season()
        if 'season' not in df_to_save.columns:
            insert_pos = 1 if 'game_id' in df_to_save.columns else 0
            df_to_save.insert(insert_pos, 'season', season_val)
        elif df_to_save['season'].isna().any():
            df_to_save['season'] = df_to_save['season'].fillna(season_val)
        
        # Ensure columns are always flattened before saving (safety check)
        # clean_nst_raw_csv should have already flattened, but this ensures consistency
        flattened_cols = _flatten_nst_columns(df_to_save.columns)
        
        # Handle duplicate column names
        seen_cols = {}
        deduplicated_cols = []
        for col in flattened_cols:
            col_normalized = normalize_column_name(col)
            if col_normalized in seen_cols:
                counter = seen_cols[col_normalized]
                seen_cols[col_normalized] = counter + 1
                col_normalized = f"{col_normalized}_{counter}"
            else:
                seen_cols[col_normalized] = 1
            deduplicated_cols.append(col_normalized)
        
        df_to_save.columns = deduplicated_cols
        logger.info(f"[get_game_players] Ensured flat columns before save. Sample: {list(df_to_save.columns)[:5]}")
        
        # Add metadata columns if not present
        # These help identify the game and season for later processing
        if 'game_id' not in df_to_save.columns:
            df_to_save.insert(0, 'game_id', game_id)
        elif df_to_save['game_id'].isna().any():
            df_to_save['game_id'] = df_to_save['game_id'].fillna(game_id)
        
        season_val = season or _infer_season()
        if 'season' not in df_to_save.columns:
            # Insert after game_id if it exists, otherwise at position 1
            insert_pos = 1 if 'game_id' in df_to_save.columns else 0
            df_to_save.insert(insert_pos, 'season', season_val)
        elif df_to_save['season'].isna().any():
            df_to_save['season'] = df_to_save['season'].fillna(season_val)
        
        # Ensure key columns exist with expected names (preserve originals too)
        # This helps with later processing while keeping all NST data intact
        
        # Map team column - create team_raw if Team exists
        for col in df_to_save.columns:
            col_lower = str(col).lower()
            if col_lower in ['team', 'team name', 'team_name'] and 'team_raw' not in df_to_save.columns:
                df_to_save['team_raw'] = df_to_save[col]
        
        # Ensure position column exists
        for col in df_to_save.columns:
            col_lower = str(col).lower()
            if col_lower in ['pos', 'position'] and 'position' not in df_to_save.columns:
                df_to_save['position'] = df_to_save[col]
        
        # Ensure player column exists (should always be present from NST)
        for col in df_to_save.columns:
            col_lower = str(col).lower()
            if 'player' in col_lower and col_lower != 'player' and 'player' not in df_to_save.columns:
                df_to_save['player'] = df_to_save[col]
        
        # Log what columns we're saving
        column_list = list(df_to_save.columns)
        logger.info(f"[get_game_players] game {game_id}: saving raw CSV with {len(df_to_save)} rows, {len(column_list)} columns")
        logger.debug(f"[get_game_players] game {game_id}: raw CSV columns: {column_list[:10]}..." if len(column_list) > 10 else f"[get_game_players] game {game_id}: raw CSV columns: {column_list}")
        
        # Save the raw CSV - this is the single source of truth
        df_to_save.to_csv(raw_path, index=False)
        logger.info(f"[get_game_players] game {game_id}: saved raw CSV immediately after scraping to {raw_path}")
        
    except Exception as e:
        logger.error(f"[get_game_players] game {game_id}: CRITICAL - failed to save raw CSV: {e}", exc_info=True)
        # Continue anyway, but this is bad - we'll have to re-scrape
    
    # 6. Process raw data into players
    game_info, game_date = _get_game_info(game_id)
    players_df = process_raw_to_players(game_id, raw_df, game_date, game_info)
    
    # 7. Save processed CSV (only essential columns)
    try:
        _save_processed_csv(players_df, players_path, game_id)
        logger.info(f"[get_game_players] game {game_id}: saved processed players CSV")
    except Exception as e:
        logger.warning(f"[get_game_players] game {game_id}: could not save processed CSV: {e}")
    
    # 8. Cache in memory
    set_cached_game(game_id, players_df)
    
    return players_df


def _find_player_column(df: pd.DataFrame) -> Optional[str]:
    """Find the player column in the DataFrame."""
    # Try to find main "Player" column
    for col in df.columns:
        col_str = str(col).lower()
        if 'player' in col_str and 'unnamed' not in col_str:
            if 'player 2' not in col_str and 'player 3' not in col_str and 'player 1' not in col_str:
                logger.info(f"Found main player column: {col}")
                return col
    
    # Try first column
    first_col = df.columns[0]
    sample = df[first_col].dropna().head(50).astype(str)
    player_like = [v for v in sample.unique() if v and 
                   v.upper() not in ['SABRES', 'HURRICANES', 'FORWARDS', 'DEFENSE', 'DEFENCE', 'FINAL', 'PERIOD', '1 2 3 FINAL'] and
                   len(v.split()) >= 2 and
                   any(c.isalpha() for c in v)]
    if len(player_like) > 10:
        logger.info(f"Using first column as player column (found {len(player_like)} player-like names)")
        return first_col
    
    # Fallback: try to find by content
    for col in df.columns:
        col_str = str(col).lower()
        if 'unnamed' in col_str or 'period' in col_str or 'team' in col_str or 'player 2' in col_str or 'player 3' in col_str:
            continue
        sample = df[col].dropna().head(50).astype(str)
        sample_clean = sample[~sample.str.upper().isin(['SABRES', 'HURRICANES', 'FORWARDS', 'DEFENSE', 'DEFENCE'])]
        if len(sample_clean) < 10:
            continue
        player_like = [v for v in sample_clean.unique() if 
                       len(v.split()) >= 2 and
                       any(c.isalpha() for c in v) and
                       not v.replace('.', '').replace('-', '').replace(' ', '').isdigit()]
        if len(player_like) >= 10:
            logger.info(f"Found player column by content: {col} ({len(player_like)} player-like names)")
            return col
    
    return df.columns[0] if len(df.columns) > 0 else None


def extract_position(row: pd.Series, espn_position: Optional[str] = None, nst_df: Optional[pd.DataFrame] = None) -> str:
    """
    Extract position from row data.
    
    Rules:
    - If ESPN mapping exists → use that
    - Else:
        - If NST includes a position column → use that
        - Otherwise infer:
            - If player has goalie stats → "G"
            - If player has no CF/CA (e.g., scratches) → "F" (default)
            - Else default "F"
    
    Position MUST be one of: C, LW, RW, F, D, G.
    """
    # 1. Try ESPN position first (but only if it's not the default 'F')
    if espn_position:
        espn_pos = str(espn_position).strip().upper()
        # Skip if it's just the default 'F' value (likely from empty ESPN merge)
        if espn_pos == 'F' and nst_df is not None:
            # Don't use default 'F' - try NST instead
            pass
        else:
            # Map common variations
            if espn_pos in ['C', 'CENTER']:
                return 'C'
            elif espn_pos in ['LW', 'LEFT WING', 'LEFT']:
                return 'LW'
            elif espn_pos in ['RW', 'RIGHT WING', 'RIGHT']:
                return 'RW'
            elif espn_pos in ['D', 'DEFENSE', 'DEFENCE', 'DEFENSEMAN', 'DEFENCEMAN']:
                return 'D'
            elif espn_pos in ['G', 'GOALIE', 'GOALTENDER', 'GOALKEEPER']:
                return 'G'
            elif espn_pos in ['F', 'FORWARD']:
                return 'F'
    
    # 2. Try NHL API roster for position (especially for goalies)
    player_name = str(row.get('player', row.get('_player_name', ''))).strip()
    if player_name:
        try:
            from puckiq_api.endpoints.helpers.player_roster import fetch_nhl_roster
            from puckiq_api.nhl_client import get_client
            # Get game_id from row if available
            game_id = row.get('game_id')
            if game_id:
                client = get_client()
                roster_players = fetch_nhl_roster(game_id, client)
                if roster_players:
                    player_name_upper = player_name.upper().strip()
                    # Try exact match
                    for roster_player in roster_players:
                        roster_name = roster_player.get('name', '').strip().upper()
                        if roster_name == player_name_upper:
                            roster_pos = roster_player.get('position', '')
                            if roster_pos in ['C', 'LW', 'RW', 'F', 'D', 'G']:
                                return roster_pos
                    # Try partial match
                    name_parts = player_name_upper.split()
                    if len(name_parts) >= 2:
                        first_name = name_parts[0]
                        last_name = name_parts[-1]
                        for roster_player in roster_players:
                            roster_name = roster_player.get('name', '').strip().upper()
                            if first_name in roster_name and last_name in roster_name:
                                roster_pos = roster_player.get('position', '')
                                if roster_pos in ['C', 'LW', 'RW', 'F', 'D', 'G']:
                                    return roster_pos
        except Exception as roster_error:
            # Silently fail - roster lookup is optional
            pass
    
    # 3. Try NST position column by matching player name
    if nst_df is not None:
        # Get player name from row (reuse from above if available)
        if not player_name:
            player_name = str(row.get('player', row.get('_player_name', ''))).strip()
        if player_name:
            # Find position column in raw NST data
            pos_col = None
            player_col = None
            for col in nst_df.columns:
                col_str = str(col).lower()
                if col_str in ['position', 'pos']:
                    pos_col = col
                if 'player' in col_str and 'unnamed' not in col_str and col_str != 'player_upper':
                    player_col = col
            
            # If we found both columns, try to match player and get position
            if pos_col and player_col:
                # Try to find matching row in raw data - use exact match first
                player_name_upper = player_name.upper().strip()
                
                # Try exact match first (case-insensitive)
                exact_match = nst_df[nst_df[player_col].astype(str).str.upper().str.strip() == player_name_upper]
                
                if exact_match.empty:
                    # Try matching first and last name separately (more flexible)
                    name_parts = player_name_upper.split()
                    if len(name_parts) >= 2:
                        first_name = name_parts[0]
                        last_name = name_parts[-1]
                        # Match rows where both first and last name appear
                        matching_rows = nst_df[
                            (nst_df[player_col].astype(str).str.upper().str.contains(first_name, na=False, regex=False)) &
                            (nst_df[player_col].astype(str).str.upper().str.contains(last_name, na=False, regex=False))
                        ]
                    else:
                        # Single name - use starts with
                        matching_rows = nst_df[nst_df[player_col].astype(str).str.upper().str.strip().str.startswith(player_name_upper, na=False)]
                else:
                    matching_rows = exact_match
                
                if not matching_rows.empty:
                    # Get position from first matching row
                    # Try to get a position value that's actually a position code (single letter)
                    for match_idx in range(min(5, len(matching_rows))):  # Check first 5 matches
                        pos_val = matching_rows.iloc[match_idx][pos_col]
                        if pd.notna(pos_val):
                            pos_str = str(pos_val).strip().upper()
                            
                            # Skip malformed values
                            if pos_str in ['1 2 3 FINAL', 'FINAL', '1', '2', '3']:
                                continue
        
                            # Position codes are typically 1-2 characters (C, D, L, R, LW, RW, G)
                            # Skip if it looks like a player name (longer than 2 chars and contains letters)
                            if len(pos_str) > 2 and any(c.isalpha() for c in pos_str):
                                # Might be a player name, skip
                                continue
        
                            # Map to standard positions
                            if pos_str in ['C', 'CENTER']:
                                return 'C'
                            elif pos_str in ['LW', 'LEFT WING', 'LEFT', 'L']:
                                return 'LW'
                            elif pos_str in ['RW', 'RIGHT WING', 'RIGHT', 'R']:
                                return 'RW'
                            elif pos_str in ['D', 'DEFENSE', 'DEFENCE', 'DEFENSEMAN', 'DEFENCEMAN']:
                                return 'D'
                            elif pos_str in ['G', 'GOALIE', 'GOALTENDER', 'GOALKEEPER']:
                                return 'G'
                            elif pos_str in ['F', 'FORWARD']:
                                return 'F'
            
            # Fallback: try to get position directly from row if it exists in processed data
            for col in ['position', 'pos', 'position_raw']:
                if col in row.index:
                    pos_val = row.get(col)
                    if pd.notna(pos_val):
                        pos_str = str(pos_val).strip().upper()
                        if pos_str in ['C', 'CENTER']:
                            return 'C'
                        elif pos_str in ['LW', 'LEFT WING', 'LEFT', 'L']:
                            return 'LW'
                        elif pos_str in ['RW', 'RIGHT WING', 'RIGHT', 'R']:
                            return 'RW'
                        elif pos_str in ['D', 'DEFENSE', 'DEFENCE', 'DEFENSEMAN', 'DEFENCEMAN']:
                            return 'D'
                        elif pos_str in ['G', 'GOALIE', 'GOALTENDER', 'GOALKEEPER']:
                            return 'G'
                        elif pos_str in ['F', 'FORWARD']:
                            return 'F'
    
    # 4. Infer from stats - check for goalie-specific stats
    goalie_indicators = ['SV%', 'SAVES', 'GOALS AGAINST', 'GAA', 'SAVE%', 'SHOTS AGAINST', 'SA']
    goalie_found = False
    for col in row.index:
        col_str = str(col).upper()
        # Check if column name indicates goalie stats
        if any(indicator in col_str for indicator in goalie_indicators):
            val = row.get(col)
            if pd.notna(val) and str(val).strip() not in ['', '-', 'nan']:
                try:
                    val_float = float(val)
                    # If it's a save percentage or GAA, definitely a goalie
                    if 'SV%' in col_str or 'SAVE%' in col_str or 'GAA' in col_str:
                        if val_float > 0:
                            return 'G'
                    # If it's saves or shots against with meaningful value, likely goalie
                    elif ('SAVES' in col_str or 'SHOTS AGAINST' in col_str) and val_float > 5:
                        goalie_found = True
                except Exception:
                    pass
    
    # Also check if player has very low CF/CA (goalies don't have shot attempts)
    if nst_df is not None:
        cf_col = get_stat_column(nst_df, 'CF')
        ca_col = get_stat_column(nst_df, 'CA')
        if cf_col and ca_col and cf_col in row.index and ca_col in row.index:
            try:
                cf_val = pd.to_numeric(row.get(cf_col), errors='coerce') or 0
                ca_val = pd.to_numeric(row.get(ca_col), errors='coerce') or 0
                # Goalies typically have 0 or very low CF/CA
                if cf_val == 0 and ca_val == 0 and goalie_found:
                    return 'G'
            except:
                pass
    
    if goalie_found:
        return 'G'
    
    # 5. Check if player has no CF/CA (might be scratch or goalie)
    cf_col = get_stat_column(nst_df, 'CF') if nst_df is not None else None
    ca_col = get_stat_column(nst_df, 'CA') if nst_df is not None else None
    
    cf = 0
    ca = 0
    if cf_col and cf_col in row.index:
        cf = pd.to_numeric(row.get(cf_col, 0), errors='coerce') or 0
    elif 'CF' in row.index:
        cf = pd.to_numeric(row.get('CF', 0), errors='coerce') or 0
    
    if ca_col and ca_col in row.index:
        ca = pd.to_numeric(row.get(ca_col, 0), errors='coerce') or 0
    elif 'CA' in row.index:
        ca = pd.to_numeric(row.get('CA', 0), errors='coerce') or 0
    
    # If CF and CA are both 0, check TOI - goalies have high TOI but 0 CF/CA
    if cf == 0 and ca == 0:
        toi_col = get_stat_column(nst_df, 'TOI') if nst_df is not None else None
        toi = 0
        if toi_col and toi_col in row.index:
            toi_val = row.get(toi_col)
            if pd.notna(toi_val):
                toi = pd.to_numeric(toi_val, errors='coerce') or 0
        elif 'TOI' in row.index:
            toi_val = row.get('TOI')
            if pd.notna(toi_val):
                toi = pd.to_numeric(toi_val, errors='coerce') or 0
        
        # If high TOI (>20 minutes) but 0 CF/CA, likely a goalie
        if toi > 20:
            # Check player name for common goalie indicators
            player_name_check = str(row.get('player', '')).upper()
            goalie_name_patterns = ['KUEMPER', 'MERILÄINEN', 'TALBOT', 'RITTICH', 'COPLEY', 'HILL', 'THOMPSON']
            if any(pattern in player_name_check for pattern in goalie_name_patterns):
                return 'G'
            # Otherwise default to F (scratch or incomplete data)
        
        return 'F'
    
    # Default to F
    return 'F'


def _normalize_player_name(name: str) -> str:
    """Normalize player name for matching."""
    if not name:
        return ""
    name = str(name).strip()
    name = name.replace('\xa0', ' ').replace('\u00a0', ' ')
    # Lowercase, remove punctuation, unify spaces
    import re
    name = name.lower()
    name = re.sub(r'[.,\-\']', '', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name


def _map_team_name_to_abbrev(team_name: str) -> Optional[str]:
    """Map team name/abbreviation to standard abbreviation."""
    if not team_name:
        return None
    
    team_upper = str(team_name).strip().upper()
    
    # Direct abbreviation match
    abbrevs = ['OTT', 'LAK', 'TOR', 'MTL', 'BOS', 'BUF', 'DET', 'FLA', 'TBL', 'CAR',
               'NJD', 'NYI', 'NYR', 'PHI', 'PIT', 'WSH', 'CHI', 'COL', 'DAL', 'MIN',
               'NSH', 'STL', 'WPG', 'ANA', 'ARI', 'CGY', 'EDM', 'SJS', 'SEA', 'VAN',
               'VGK', 'CBJ', 'UTA']
    if team_upper in abbrevs:
        return team_upper
    
    # Name to abbreviation mapping
    name_map = {
        'OTTAWA': 'OTT', 'SENATORS': 'OTT',
        'LOS ANGELES': 'LAK', 'KINGS': 'LAK', 'L.A': 'LAK', 'L.A.': 'LAK', 'LA': 'LAK',
        'TORONTO': 'TOR', 'MAPLE LEAFS': 'TOR', 'LEAFS': 'TOR',
        'MONTREAL': 'MTL', 'CANADIENS': 'MTL', 'HABS': 'MTL',
        'BOSTON': 'BOS', 'BRUINS': 'BOS',
        'BUFFALO': 'BUF', 'SABRES': 'BUF',
        'DETROIT': 'DET', 'RED WINGS': 'DET', 'WINGS': 'DET',
        'FLORIDA': 'FLA', 'PANTHERS': 'FLA',
        'TAMPA BAY': 'TBL', 'LIGHTNING': 'TBL', 'TAMPA': 'TBL', 'TB': 'TBL',
        'CAROLINA': 'CAR', 'HURRICANES': 'CAR', 'CANES': 'CAR',
        'NEW JERSEY': 'NJD', 'DEVILS': 'NJD', 'NJ': 'NJD',
        'NEW YORK ISLANDERS': 'NYI', 'ISLANDERS': 'NYI', 'ISLES': 'NYI',
        'NEW YORK RANGERS': 'NYR', 'RANGERS': 'NYR',
        'PHILADELPHIA': 'PHI', 'FLYERS': 'PHI',
        'PITTSBURGH': 'PIT', 'PENGUINS': 'PIT', 'PENS': 'PIT',
        'WASHINGTON': 'WSH', 'CAPITALS': 'WSH', 'CAPS': 'WSH',
        'CHICAGO': 'CHI', 'BLACKHAWKS': 'CHI', 'HAWKS': 'CHI',
        'COLORADO': 'COL', 'AVALANCHE': 'COL', 'AVS': 'COL',
        'DALLAS': 'DAL', 'STARS': 'DAL',
        'MINNESOTA': 'MIN', 'WILD': 'MIN',
        'NASHVILLE': 'NSH', 'PREDATORS': 'NSH', 'PREDS': 'NSH',
        'ST. LOUIS': 'STL', 'BLUES': 'STL',
        'WINNIPEG': 'WPG', 'JETS': 'WPG',
        'ANAHEIM': 'ANA', 'DUCKS': 'ANA',
        'ARIZONA': 'ARI', 'COYOTES': 'ARI', 'YOTES': 'ARI',
        'CALGARY': 'CGY', 'FLAMES': 'CGY',
        'EDMONTON': 'EDM', 'OILERS': 'EDM',
        'SAN JOSE': 'SJS', 'SHARKS': 'SJS', 'SJ': 'SJS',
        'SEATTLE': 'SEA', 'KRAKEN': 'SEA',
        'VANCOUVER': 'VAN', 'CANUCKS': 'VAN', 'NUCKS': 'VAN',
        'VEGAS': 'VGK', 'GOLDEN KNIGHTS': 'VGK', 'KNIGHTS': 'VGK',
        'COLUMBUS': 'CBJ', 'BLUE JACKETS': 'CBJ', 'JACKETS': 'CBJ',
        'UTAH': 'UTA', 'MAMMOTH': 'UTA',
    }
    
    for name, abbrev in name_map.items():
        if name in team_upper:
            return abbrev
    
    return None


def _classify_row_type(row: pd.Series, df: pd.DataFrame) -> str:
    """
    Classify row as 'on-ice' or 'individual' based on explicit column presence.
    
    Uses pyhockey-style approach:
    - On-ice stats have CA (Corsi Against) - individual stats don't
    - On-ice stats have both CF and CA with meaningful values
    - Individual stats typically have iCF but no CA
    
    Falls back to activity-based heuristic if column checks are ambiguous.
    """
    # Method 1: Explicit column presence check (most reliable)
    # On-ice stats have CA (Corsi Against), individual stats don't
    ca_col = get_stat_column(df, 'CA')
    cf_col = get_stat_column(df, 'CF')
    icf_col = get_stat_column(df, 'iCF')
    
    has_ca = False
    has_cf = False
    has_icf = False
    
    # Check for CA (definitive on-ice indicator)
    if ca_col and ca_col in row.index:
        try:
            ca_val = row[ca_col]
            if isinstance(ca_val, pd.Series):
                ca_val = ca_val.iloc[0] if len(ca_val) > 0 else None
            if pd.notna(ca_val):
                ca_num = pd.to_numeric(ca_val, errors='coerce')
                if pd.notna(ca_num) and ca_num > 0:
                    has_ca = True
        except (KeyError, IndexError, ValueError, TypeError):
            pass
    
    # Check for CF
    if cf_col and cf_col in row.index:
        try:
            cf_val = row[cf_col]
            if isinstance(cf_val, pd.Series):
                cf_val = cf_val.iloc[0] if len(cf_val) > 0 else None
            if pd.notna(cf_val):
                cf_num = pd.to_numeric(cf_val, errors='coerce')
                if pd.notna(cf_num) and cf_num > 0:
                    has_cf = True
        except (KeyError, IndexError, ValueError, TypeError):
            pass
    
    # Check for iCF (individual stat indicator)
    if icf_col and icf_col in row.index:
        try:
            icf_val = row[icf_col]
            if isinstance(icf_val, pd.Series):
                icf_val = icf_val.iloc[0] if len(icf_val) > 0 else None
            if pd.notna(icf_val):
                icf_num = pd.to_numeric(icf_val, errors='coerce')
                if pd.notna(icf_num) and icf_num > 0:
                    has_icf = True
        except (KeyError, IndexError, ValueError, TypeError):
            pass
    
    # Decision logic
    if has_ca:
        # Has CA = definitely on-ice stats
        return 'on-ice'
    elif has_icf and not has_ca:
        # Has iCF but no CA = individual stats
        return 'individual'
    elif has_cf and not has_ca:
        # Has CF but no CA = likely individual (but could be incomplete data)
        # Use activity-based fallback
        pass
    else:
        # Ambiguous - use activity-based fallback
        pass
    
    # Method 2: Activity-based heuristic (fallback)
    # Calculate CF + CA activity
    cf_val = 0
    ca_val = 0
    
    if cf_col and cf_col in row.index:
        try:
            cf_val_raw = row[cf_col]
            if isinstance(cf_val_raw, pd.Series):
                cf_val_raw = cf_val_raw.iloc[0] if len(cf_val_raw) > 0 else 0
            if pd.notna(cf_val_raw):
                cf_val = float(pd.to_numeric(cf_val_raw, errors='coerce') or 0)
        except (KeyError, IndexError, ValueError, TypeError):
            cf_val = 0
    
    if ca_col and ca_col in row.index:
        try:
            ca_val_raw = row[ca_col]
            if isinstance(ca_val_raw, pd.Series):
                ca_val_raw = ca_val_raw.iloc[0] if len(ca_val_raw) > 0 else 0
            if pd.notna(ca_val_raw):
                ca_val = float(pd.to_numeric(ca_val_raw, errors='coerce') or 0)
        except (KeyError, IndexError, ValueError, TypeError):
            ca_val = 0
    
    activity = cf_val + ca_val
    
    # Activity > 5 typically indicates on-ice stats
    if activity > 5:
        return 'on-ice'
    else:
        return 'individual'


def _get_row_completeness(row: pd.Series, df: pd.DataFrame) -> float:
    """Calculate completeness score for a row (0-1)."""
    # Count percentage columns that are populated
    pct_cols = [col for col in df.columns if '%' in str(col) or 'Percent' in str(col)]
    if not pct_cols:
        return 0.5  # Default if no percentage columns
    
    populated = 0
    for col in pct_cols:
        if col not in row.index:
            continue
        val = row[col]  # Use direct indexing
        # Ensure scalar (not Series)
        if isinstance(val, pd.Series):
            val = val.iloc[0] if len(val) > 0 else None
        # Check if value is not null and is a scalar (not a Series)
        if val is not None and pd.notna(val):
            val_str = str(val).strip()
            if val_str not in ['', '-', 'nan', 'None']:
                try:
                    float(val)
                    populated += 1
                except (ValueError, TypeError):
                    pass
    
    return populated / len(pct_cols) if pct_cols else 0.5


def _process_player_rows(df: pd.DataFrame, player_col: str) -> dict:
    """
    Process player rows and select the correct row per player.
    
    For each player:
    - Group rows by normalized player name
    - Classify as on-ice (activity > 5) or individual (activity <= 5)
    - Select best row:
        - If any on-ice rows exist: choose on-ice row with highest TOI and most complete % columns
        - Else: choose most complete individual row
    - DO NOT sum or merge rows
    """
    players_dict = {}
    
    # Group rows by normalized player name
    player_groups = {}
    
    try:
        for idx, row in df.iterrows():
            try:
                # Get player name - ensure scalar
                player_name_raw = row.get(player_col, "") if player_col in row.index else ""
                if isinstance(player_name_raw, pd.Series):
                    player_name_raw = player_name_raw.iloc[0] if len(player_name_raw) > 0 else ""
                player_name = str(player_name_raw).strip()
                player_name = player_name.replace('\xa0', ' ').replace('\u00a0', ' ').strip()
                
                if not player_name or len(player_name) < 2:
                    continue
                
                # Normalize name for grouping
                normalized_name = _normalize_player_name(player_name)
                if not normalized_name:
                    continue
                
                # Classify row type
                row_type = _classify_row_type(row, df)
                
                # Get TOI
                toi = None
                toi_cols = [col for col in df.columns if 'TOI' in str(col).upper() and 'SHOTS' not in str(col).upper() and 'SAVES' not in str(col).upper() and 'PERIOD' not in str(col).upper()]
                for col in toi_cols:
                    try:
                        if col not in row.index:
                            continue
                        val = row[col]  # Use direct indexing
                        # Ensure scalar
                        if isinstance(val, pd.Series):
                            val = val.iloc[0] if len(val) > 0 else None
                        if pd.notna(val) and val is not None:
                            if isinstance(val, (int, float)):
                                toi = float(val)
                                break
                            elif isinstance(val, str) and ':' in val:
                                parts = val.split(':')
                                if len(parts) == 2:
                                    try:
                                        toi = float(parts[0]) + (float(parts[1]) / 60.0)
                                        break
                                    except (ValueError, TypeError):
                                        pass
                    except (KeyError, IndexError, ValueError, TypeError):
                        continue
                
                # Get completeness
                completeness = _get_row_completeness(row, df)
                
                if normalized_name not in player_groups:
                    player_groups[normalized_name] = []
                
                player_groups[normalized_name].append({
                    'idx': idx,
                    'row': row,
                    'name': player_name,
                    'type': row_type,
                    'toi': toi or 0,
                    'completeness': completeness
                })
            except Exception as e:
                import traceback
                # Only log first few errors to avoid spam
                if idx < 10:
                    logger.warning(f"Error processing row {idx}: {e}\n{traceback.format_exc()}")
                continue
        
        # Select best row for each player
        for normalized_name, rows in player_groups.items():
            on_ice_rows = [r for r in rows if r['type'] == 'on-ice']
            individual_rows = [r for r in rows if r['type'] == 'individual']
            
            selected_row = None
            
            if on_ice_rows:
                # Choose on-ice row with highest TOI and most complete % columns
                selected_row = max(on_ice_rows, key=lambda r: (r['toi'], r['completeness']))
            elif individual_rows:
                # Choose most complete individual row
                selected_row = max(individual_rows, key=lambda r: r['completeness'])
        else:
            # Fallback: use first row
            selected_row = rows[0]
        
        # Convert selected row to dict
        player_data = {}
        row = selected_row['row']
        player_name = selected_row['name']
        
        for col in df.columns:
            try:
                # Get value - handle case where col might not exist or return Series
                if col not in row.index:
                    continue
                value = row[col]  # Use direct indexing instead of .get() to avoid Series issues
                
                # Ensure value is scalar (not Series)
                if isinstance(value, pd.Series):
                    value = value.iloc[0] if len(value) > 0 else None
                
                if pd.notna(value):
                    col_str = str(col).upper()
                    if 'TOI' in col_str and 'SHOTS' not in col_str and 'SAVES' not in col_str and 'PERIOD' not in col_str:
                        if isinstance(value, (int, float)):
                            player_data["_toi_minutes"] = float(value)
                        elif isinstance(value, str) and ':' in value:
                            parts = value.split(':')
                            if len(parts) == 2:
                                try:
                                    player_data["_toi_minutes"] = float(parts[0]) + (float(parts[1]) / 60.0)
                                except (ValueError, TypeError):
                                    pass
                    
                    if isinstance(value, (int, float)):
                        player_data[str(col)] = float(value) if isinstance(value, float) else int(value)
                    else:
                        player_data[str(col)] = str(value)
            except Exception:
                pass
            
            player_data["_player_name"] = player_name
            player_data["player"] = player_name
            player_data["_row_type"] = selected_row['type']
            
            players_dict[normalized_name.upper()] = player_data
        
        logger.info(f"Processed {len(players_dict)} unique players from {len(df)} rows")
    except Exception as e:
        import traceback
        logger.error(f"Error in _process_player_rows: {e}\n{traceback.format_exc()}")
        raise
    
    return players_dict


def _merge_espn_mapping(players_df: pd.DataFrame, mapping_df: pd.DataFrame) -> pd.DataFrame:
    """Merge ESPN player-team-position mapping with players DataFrame."""
    if mapping_df.empty:
        logger.warning("ESPN mapping empty")
        players_df["team_full"] = ""
        players_df["team_abbrev"] = ""
        players_df["position_raw"] = "F"
        players_df["is_home"] = False
        players_df["team"] = ""
        return players_df
    
    mapping_df["player"] = mapping_df["player"].astype(str).str.strip()
    logger.info(f"Sample ESPN names: {mapping_df['player'].head(3).tolist()}")
    
    players_df["player_upper"] = players_df["player"].astype(str).str.upper().str.strip()
    mapping_df["player_upper"] = mapping_df["player"].astype(str).str.upper().str.strip()
    
    merged = players_df.merge(
        mapping_df[["player_upper", "team_full", "team_abbrev", "position_raw", "is_home"]],
        on="player_upper",
        how="left"
    )
    
    logger.info(f"After merge: {len(merged)} rows, matched: {merged['team_abbrev'].notna().sum()}")
    
    merged = merged.drop(columns=["player_upper"], errors="ignore")
    merged["team"] = merged["team_abbrev"].fillna(merged["team_full"]).fillna("")
    # Don't overwrite position_raw if it's already set from NST extraction
    # Only fillna if it's truly missing (not just from ESPN merge)
    if "position_raw" in merged.columns:
        # Preserve existing position_raw values, only fill truly missing ones
        merged["position_raw"] = merged["position_raw"].fillna("F")
    else:
        merged["position_raw"] = "F"
    merged["is_home"] = merged["is_home"].fillna(False)
    
    return merged


def _sort_players(players_df: pd.DataFrame, game_info: Optional[dict]) -> pd.DataFrame:
    """
    Sort players by: team (home first) → position (C < LW < RW < F < D < G) → name (alphabetical).
    
    Sorting rules:
    1. Home team first (is_home=True)
    2. Within team: position order C < LW < RW < F < D < G
    3. Alphabetically by player name
    """
    if players_df.empty:
        return players_df
    
    # Position sort order: C < LW < RW < F < D < G
    position_order = {'C': 1, 'LW': 2, 'RW': 3, 'F': 4, 'D': 5, 'G': 6}
    
    # Create sort columns
    # 1. Team sort: home team first (0 = home, 1 = away)
    if "is_home" in players_df.columns:
        players_df["_team_sort"] = players_df["is_home"].apply(lambda v: 0 if v else 1)
    elif game_info:
        home_team_abbrev = game_info.get("home_team") or game_info.get("homeAbbrev") or ""
        if home_team_abbrev and "team_abbrev" in players_df.columns:
            players_df["_team_sort"] = (players_df["team_abbrev"] != home_team_abbrev).astype(int)
        else:
            players_df["_team_sort"] = 1  # Default to away if can't determine
    else:
        players_df["_team_sort"] = 1  # Default to away if no game info
    
    # 2. Position sort
    if "position" in players_df.columns:
        players_df["_position_sort"] = players_df["position"].apply(lambda p: position_order.get(str(p).upper(), 99))
    elif "position_raw" in players_df.columns:
        players_df["_position_sort"] = players_df["position_raw"].apply(lambda p: position_order.get(str(p).upper(), 99))
    else:
        players_df["_position_sort"] = 99  # Unknown position goes last
    
    # 3. Name sort (alphabetical)
    if "player" in players_df.columns:
        players_df["_name_sort"] = players_df["player"].astype(str).str.upper().str.strip()
    else:
        players_df["_name_sort"] = ""
    
    # Sort by: team → position → name
    players_df = players_df.sort_values(["_team_sort", "_position_sort", "_name_sort"], ascending=[True, True, True])
    
    # Drop temporary sort columns
    players_df = players_df.drop(columns=["_team_sort", "_position_sort", "_name_sort"], errors="ignore")
    
    logger.info(f"Sorted {len(players_df)} players: team → position → name")
    
    return players_df

