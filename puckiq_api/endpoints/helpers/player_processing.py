"""Utilities for processing player data from NST."""

import logging
from typing import Optional, Dict, Tuple
import pandas as pd

logger = logging.getLogger(__name__)


def extract_toi_from_row(row: Dict) -> float:
    """Extract TOI from NST data row."""
    toi = 0.0
    
    for col_name in row.keys():
        col_str = str(col_name).upper()
        if 'TOI' in col_str and 'SHOTS AGAINST' not in col_str and 'SAVES' not in col_str and 'PERIOD' not in col_str:
            try:
                toi_val = row.get(col_name)
                if pd.notna(toi_val):
                    if isinstance(toi_val, str):
                        parts = toi_val.strip().split()
                        if parts:
                            last_val = parts[-1]
                            if ':' in last_val:
                                time_parts = last_val.split(':')
                                if len(time_parts) == 2:
                                    try:
                                        minutes = float(time_parts[0])
                                        seconds = float(time_parts[1])
                                        toi = minutes + (seconds / 60.0)
                                        break
                                    except:
                                        pass
                            else:
                                try:
                                    toi_float = float(last_val)
                                    if toi_float > 0:
                                        toi = toi_float
                                        break
                                except:
                                    pass
                    else:
                        try:
                            toi_float = float(toi_val)
                            if toi_float > 0:
                                toi = toi_float
                                break
                        except (ValueError, TypeError):
                            pass
            except:
                continue
    
    return toi


def format_player_from_nst(row: Dict, roster_dict: Dict) -> Optional[Dict]:
    """Format NST player data."""
    player_name = str(row.get("player", row.get("_player_name", ""))).strip()
    if not player_name:
        return None
    
    player_name_upper = player_name.upper().strip()
    
    # Extract team info
    team = row.get("team", "")
    team_abbrev = row.get("team_abbrev", "")
    team_full = row.get("team_full", "")
    
    if pd.isna(team) or str(team).lower() == "nan":
        team = team_abbrev if not pd.isna(team_abbrev) and str(team_abbrev).lower() != "nan" else ""
    else:
        team = str(team).strip()
    
    if pd.isna(team_abbrev) or str(team_abbrev).lower() == "nan":
        team_abbrev = ""
    else:
        team_abbrev = str(team_abbrev).strip()
    
    if pd.isna(team_full) or str(team_full).lower() == "nan":
        team_full = ""
    else:
        team_full = str(team_full).strip()
    
    # Extract position
    pos_type = row.get("position_raw", "")
    if pd.isna(pos_type) or str(pos_type).lower() == "nan" or not str(pos_type).strip():
        pos_type = "F"
    else:
        pos_type = str(pos_type).strip().upper()
        if not pos_type:
            pos_type = "F"
    
    # Extract rating
    try:
        rating = float(row.get("rating", 0.0)) if pd.notna(row.get("rating")) else 0.0
    except (ValueError, TypeError):
        rating = 0.0
    
    # Extract TOI
    toi = extract_toi_from_row(row)
    
    # Try to find playerId from row first, then from roster
    player_id = None
    if "playerId" in row and pd.notna(row.get("playerId")):
        try:
            player_id = int(row.get("playerId"))
        except (ValueError, TypeError):
            pass
    
    # Fallback to roster lookup if not in row
    if not player_id:
        player_id = roster_dict.get(player_name_upper)
    
    player_data = {
        "name": player_name_upper,
        "team": team,
        "teamFull": team_full if team_full else None,
        "teamAbbrev": team_abbrev if team_abbrev else team,
        "rating": round(rating, 1),
        "position": pos_type,
        "toi": round(toi, 2) if toi else 0.0
    }
    
    # Generate NHL headshot URL from player ID
    if player_id:
        player_data["playerId"] = player_id
        # NHL headshot URL format: https://assets.nhle.com/mugs/nhl/{playerId}.png
        # This format redirects to the current season/team image
        player_data["headshotUrl"] = f"https://assets.nhle.com/mugs/nhl/{player_id}.png"
    
    return player_data


def get_team_abbrevs_from_df(df: pd.DataFrame) -> Tuple[str, str]:
    """Extract home/away teams from DataFrame."""
    home_team = ""
    away_team = ""
    
    if "is_home" in df.columns and "team_abbrev" in df.columns:
        home_teams = df[df["is_home"] == True]["team_abbrev"].unique()
        away_teams = df[df["is_home"] == False]["team_abbrev"].unique()
        if len(home_teams) > 0:
            home_team = str(home_teams[0])
        if len(away_teams) > 0:
            away_team = str(away_teams[0])
    
    return home_team, away_team

