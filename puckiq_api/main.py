import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import OUT_DIR
from .endpoints import games, standings, team_logos, health
from .period_watcher import start_period_watcher, stop_period_watcher

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# FastAPI app
app = FastAPI(title="PuckIQ API", version="2.0.0")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(games.router)
app.include_router(standings.router)
app.include_router(team_logos.router)
app.include_router(health.router)


@app.get("/")
async def root():
    """API info endpoint."""
    return {
        "name": "PuckIQ API",
        "version": "2.0.0",
        "description": "API for NHL game data and lineups",
        "endpoints": {
            "/": "API information",
            "/games": "Get today's NHL games (or yesterday's if no games today)",
            "/games/yesterday": "Get yesterday's NHL games",
            "/games/{game_id}/players": "Get player ratings for a specific game",
            "/standings": "Get NHL standings from ESPN API",
            "/teams/logos": "Get team logos from ESPN API",
            "/health": "Health check"
        }
    }


@app.on_event("startup")
async def startup_event():
    """Initialize on startup."""
    logger.info("Starting PuckIQ API")
    logger.info(f"Output directory: {OUT_DIR}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Start period watcher
    try:
        start_period_watcher()
        logger.info("Period watcher started")
    except Exception as e:
        logger.error(f"Error starting period watcher: {e}", exc_info=True)


@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown on app shutdown."""
    logger.info("Shutting down PuckIQ API")
    
    # Stop period watcher
    try:
        stop_period_watcher()
        logger.info("Period watcher stopped")
    except Exception as e:
        logger.error(f"Error stopping period watcher: {e}", exc_info=True)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

