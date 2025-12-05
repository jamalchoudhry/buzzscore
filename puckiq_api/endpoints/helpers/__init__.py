"""Helper modules for game endpoints."""

# Game formatting
from .game_formatting import format_start_time, format_game_from_nhl

# Date utilities
from .date_utils import get_today_first_puck_drop, get_tomorrow_first_puck_drop

# Stats extraction
from .stats_extraction import (
    extract_nhl_player_stats,
    extract_nst_player_stats,
    extract_moneypuck_player_stats
)

# Game list
from .game_list import get_games_with_date_filtering, format_games_from_nst

# Player endpoints
from .player_endpoints import (
    get_players_for_game,
    get_debug_data_for_game,
    get_raw_players_for_game,
    get_player_stats_aggregated
)

# Event extraction
from .event_extraction import extract_game_events, extract_game_goals

# Existing helpers
from .player_roster import (
    fetch_nhl_roster,
    get_roster_dict,
    extract_player_name,
    get_roster_spots,
    format_roster_player
)
from .player_processing import (
    format_player_from_nst,
    get_team_abbrevs_from_df,
    extract_toi_from_row
)
from .error_handling import (
    validate_pbp_structure,
    validate_boxscore_structure,
    handle_player_endpoint_error
)

__all__ = [
    # Game formatting
    'format_start_time',
    'format_game_from_nhl',
    # Date utils
    'get_today_first_puck_drop',
    'get_tomorrow_first_puck_drop',
    # Stats extraction
    'extract_nhl_player_stats',
    'extract_nst_player_stats',
    'extract_moneypuck_player_stats',
    # Game list
    'get_games_with_date_filtering',
    'format_games_from_nst',
    # Player endpoints
    'get_players_for_game',
    'get_debug_data_for_game',
    'get_raw_players_for_game',
    'get_player_stats_aggregated',
    # Event extraction
    'extract_game_events',
    'extract_game_goals',
    # Player roster
    'fetch_nhl_roster',
    'get_roster_dict',
    'extract_player_name',
    'get_roster_spots',
    'format_roster_player',
    # Player processing
    'format_player_from_nst',
    'get_team_abbrevs_from_df',
    'extract_toi_from_row',
    # Error handling
    'validate_pbp_structure',
    'validate_boxscore_structure',
    'handle_player_endpoint_error',
]
