"""Error handling utilities for player endpoints."""

import logging
from typing import Optional, Dict
from fastapi import HTTPException

logger = logging.getLogger(__name__)


def validate_pbp_structure(pbp: Optional[Dict]) -> bool:
    """Validate play-by-play structure."""
    if pbp is None:
        return False
    if not isinstance(pbp, dict):
        logger.warning(f"PBP is not a dict: {type(pbp)}")
        return False
    return True


def validate_boxscore_structure(boxscore: Optional[Dict]) -> bool:
    """Validate boxscore structure."""
    if boxscore is None:
        return False
    if not isinstance(boxscore, dict):
        logger.warning(f"Boxscore is not a dict: {type(boxscore)}")
        return False
    return True


def handle_player_endpoint_error(e: Exception, game_id: int, logger_instance: logging.Logger) -> HTTPException:
    """Centralized error handling for player endpoints."""
    error_msg = str(e)
    error_type = type(e).__name__
    
    logger_instance.error(
        f"[PLAYERS] Error for game {game_id}: {error_type} - {error_msg}",
        exc_info=True
    )
    
    # Handle specific error types
    if isinstance(e, ValueError) and "No player data found" in error_msg:
        # This is expected for live games without NST data - return 200 with empty array
        return HTTPException(
            status_code=200,  # Return 200, not 500, since this is expected
            detail="No player data available yet"
        )
    
    # Generic error
    return HTTPException(
        status_code=500,
        detail=f"Error fetching players for game {game_id}: {error_msg}"
    )

