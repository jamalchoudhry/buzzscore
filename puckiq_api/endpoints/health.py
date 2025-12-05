import logging
from datetime import datetime
from fastapi import APIRouter

from ..config import OUT_DIR

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "out_dir": str(OUT_DIR),
        "out_dir_exists": OUT_DIR.exists()
    }

