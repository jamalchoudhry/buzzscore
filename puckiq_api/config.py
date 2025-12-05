from pathlib import Path

# Position ordering for sorting
POSITION_ORDER = {
    "C": 0,
    "LW": 1,
    "RW": 2,
    "F": 3,
    "D": 4,
    "G": 5,
}

def position_sort_key(pos: str) -> int:
    """Convert position code to sort order (forwards first, then defense, then goalies)."""
    return POSITION_ORDER.get(str(pos).upper(), 99)

# Configuration
OUT_DIR = Path("out/puckiq")

# Cache TTLs
GAME_CACHE_TTL = 300  # 5 minutes
ESPN_LOGOS_CACHE_TTL = 600  # 10 minutes

# ESPN API
ESPN_BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl"

# Team abbreviation mapping from ESPN to our format
ESPN_TEAM_MAP = {
    "ANA": "ANA", "ARI": "ARI", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY",
    "CAR": "CAR", "CHI": "CHI", "COL": "COL", "CBJ": "CBJ", "DAL": "DAL",
    "DET": "DET", "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "LAK": "LAK",
    "MIN": "MIN", "MTL": "MTL", "NSH": "NSH", "NJ": "NJD", "NJD": "NJD",
    "NYI": "NYI", "NYR": "NYR", "OTT": "OTT", "PHI": "PHI", "PIT": "PIT",
    "SJ": "SJS", "SJS": "SJS", "SEA": "SEA", "STL": "STL", "TB": "TBL",
    "TBL": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
    "WPG": "WPG", "WSH": "WSH"
}

