import logging
from fastapi import APIRouter, HTTPException

from ..espn_client import get_espn_team_logos

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/teams/logos")
async def get_team_logos():
    """Get team logos from ESPN API."""
    logger.info("Request for team logos")
    
    try:
        logos = get_espn_team_logos()
        
        return {
            "logos": logos,
            "count": len(logos)
        }
        
    except Exception as e:
        logger.error(f"Error fetching team logos: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching team logos: {str(e)}")

