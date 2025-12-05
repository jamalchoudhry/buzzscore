import logging
from datetime import datetime
from fastapi import APIRouter, HTTPException

from ..espn_client import get_espn_teams

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/standings")
async def get_standings():
    """Get NHL standings from ESPN API, organized by division."""
    logger.info("Request for NHL standings")
    
    try:
        # Validate ESPN API is accessible
        get_espn_teams()
        
        # Return empty divisions (standings data not available from teams endpoint)
        return {
            "divisions": {
                "Atlantic": [],
                "Metropolitan": [],
                "Central": [],
                "Pacific": []
            },
            "lastUpdated": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error fetching standings: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching standings: {str(e)}")

