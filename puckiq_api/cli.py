"""
CLI tool for manually scraping game data.

Usage:
    python3 -m puckiq_api.cli scrape <game_id> [--nst-only] [--moneypuck-only] [--force] [--verbose]
    python3 -m puckiq_api.cli scrape-date <date> [--nst-only] [--moneypuck-only] [--force] [--verbose]
"""

import argparse
import logging
import sys
from typing import List, Optional
from datetime import datetime

from .game_processor import process_game_players
from .moneypuck_scraper import scrape_game_advanced_stats
from .nhl_client import get_client
from pipeline.schedule import get_games_for_date

logger = logging.getLogger(__name__)


def setup_logging(verbose: bool = False):
    """Configure logging based on verbosity."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )


def scrape_game(
    game_id: int,
    nst_only: bool = False,
    moneypuck_only: bool = False,
    force: bool = False,
    verbose: bool = False
) -> bool:
    """
    Scrape data for a single game.
    
    Returns:
        True if scraping was successful, False otherwise
    """
    setup_logging(verbose)
    
    success = True
    
    # Scrape NST data
    if not moneypuck_only:
        try:
            logger.info(f"Scraping NST data for game {game_id}...")
            df = process_game_players(game_id, season=None, force=force)
            if df.empty:
                logger.warning(f"No NST data found for game {game_id}")
            else:
                logger.info(f"✓ NST data scraped successfully ({len(df)} players)")
        except ValueError as e:
            logger.error(f"✗ NST scraping failed: {e}")
            success = False
        except Exception as e:
            logger.error(f"✗ NST scraping error: {e}", exc_info=verbose)
            success = False
    
    # Scrape Moneypuck data
    if not nst_only:
        try:
            logger.info(f"Scraping Moneypuck data for game {game_id}...")
            stats = scrape_game_advanced_stats(game_id, force=force)
            if stats:
                logger.info(f"✓ Moneypuck data scraped successfully")
            else:
                logger.warning(f"No Moneypuck data found for game {game_id}")
        except Exception as e:
            logger.error(f"✗ Moneypuck scraping error: {e}", exc_info=verbose)
            success = False
    
    return success


def scrape_games_for_date(
    date: str,
    nst_only: bool = False,
    moneypuck_only: bool = False,
    force: bool = False,
    verbose: bool = False
) -> bool:
    """
    Scrape data for all games on a specific date.
    
    Args:
        date: Date in YYYY-MM-DD format
    
    Returns:
        True if all scrapes were successful, False otherwise
    """
    setup_logging(verbose)
    
    try:
        # Parse date
        try:
            datetime.strptime(date, '%Y-%m-%d')
        except ValueError:
            logger.error(f"Invalid date format: {date}. Use YYYY-MM-DD format.")
            return False
        
        logger.info(f"Fetching games for date {date}...")
        games = get_games_for_date(date)
        
        if not games:
            logger.warning(f"No games found for date {date}")
            return False
        
        logger.info(f"Found {len(games)} games for {date}")
        
        success_count = 0
        fail_count = 0
        
        for game in games:
            game_id = game.get('gamePk')
            if not game_id:
                logger.warning(f"Skipping game without gamePk: {game}")
                continue
            
            home_team = game.get('home_team', 'UNK')
            away_team = game.get('away_team', 'UNK')
            logger.info(f"\n{'='*60}")
            logger.info(f"Scraping game {game_id}: {away_team} @ {home_team}")
            logger.info(f"{'='*60}")
            
            if scrape_game(game_id, nst_only, moneypuck_only, force, verbose):
                success_count += 1
            else:
                fail_count += 1
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Scraping complete: {success_count} succeeded, {fail_count} failed")
        logger.info(f"{'='*60}")
        
        return fail_count == 0
        
    except Exception as e:
        logger.error(f"Error scraping games for date {date}: {e}", exc_info=verbose)
        return False


def scrape_live_games(
    nst_only: bool = False,
    moneypuck_only: bool = False,
    force: bool = False,
    verbose: bool = False
) -> bool:
    """
    Scrape data for all live games.
    
    Returns:
        True if all scrapes were successful, False otherwise
    """
    setup_logging(verbose)
    
    try:
        client = get_client()
        today = datetime.now().strftime("%Y-%m-%d")
        
        logger.info(f"Fetching live games for {today}...")
        schedule_data = client.get_schedule(today)
        
        if not schedule_data:
            logger.warning(f"No schedule data found for {today}")
            return False
        
        # Extract games from schedule
        games = []
        if 'gameWeek' in schedule_data:
            for week in schedule_data.get('gameWeek', []):
                games.extend(week.get('games', []))
        elif 'games' in schedule_data:
            games = schedule_data['games']
        elif 'scoreboard' in schedule_data and 'games' in schedule_data['scoreboard']:
            games = schedule_data['scoreboard']['games']
        
        # Filter for live games
        live_games = []
        for game in games:
            if client.is_game_live(game):
                live_games.append(game)
        
        if not live_games:
            logger.info(f"No live games found for {today}")
            return True
        
        logger.info(f"Found {len(live_games)} live games")
        
        success_count = 0
        fail_count = 0
        
        for game in live_games:
            game_id = game.get('id')
            if not game_id:
                continue
            
            home_team = game.get('homeTeam', {}).get('abbrev', 'UNK')
            away_team = game.get('awayTeam', {}).get('abbrev', 'UNK')
            
            logger.info(f"\n{'='*60}")
            logger.info(f"Scraping live game {game_id}: {away_team} @ {home_team}")
            logger.info(f"{'='*60}")
            
            if scrape_game(game_id, nst_only, moneypuck_only, force, verbose):
                success_count += 1
            else:
                fail_count += 1
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Scraping complete: {success_count} succeeded, {fail_count} failed")
        logger.info(f"{'='*60}")
        
        return fail_count == 0
        
    except Exception as e:
        logger.error(f"Error scraping live games: {e}", exc_info=verbose)
        return False


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Manual scraper for NHL game data',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Scrape both NST and Moneypuck for a game
  python3 -m puckiq_api.cli scrape 2025020353
  
  # Scrape only NST data
  python3 -m puckiq_api.cli scrape 2025020353 --nst-only
  
  # Scrape only Moneypuck data
  python3 -m puckiq_api.cli scrape 2025020353 --moneypuck-only
  
  # Force re-scrape (ignore cache)
  python3 -m puckiq_api.cli scrape 2025020353 --force
  
  # Scrape all games from a date
  python3 -m puckiq_api.cli scrape-date 2025-11-24
  
  # Scrape all live games
  python3 -m puckiq_api.cli scrape-live
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # Scrape single game
    scrape_parser = subparsers.add_parser('scrape', help='Scrape a single game')
    scrape_parser.add_argument('game_id', type=int, help='NHL game ID')
    scrape_parser.add_argument('--nst-only', action='store_true', help='Scrape only NST data')
    scrape_parser.add_argument('--moneypuck-only', action='store_true', help='Scrape only Moneypuck data')
    scrape_parser.add_argument('--force', action='store_true', help='Force re-scrape (ignore cache)')
    scrape_parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    
    # Scrape by date
    date_parser = subparsers.add_parser('scrape-date', help='Scrape all games from a date')
    date_parser.add_argument('date', type=str, help='Date in YYYY-MM-DD format')
    date_parser.add_argument('--nst-only', action='store_true', help='Scrape only NST data')
    date_parser.add_argument('--moneypuck-only', action='store_true', help='Scrape only Moneypuck data')
    date_parser.add_argument('--force', action='store_true', help='Force re-scrape (ignore cache)')
    date_parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    
    # Scrape live games
    live_parser = subparsers.add_parser('scrape-live', help='Scrape all live games')
    live_parser.add_argument('--nst-only', action='store_true', help='Scrape only NST data')
    live_parser.add_argument('--moneypuck-only', action='store_true', help='Scrape only Moneypuck data')
    live_parser.add_argument('--force', action='store_true', help='Force re-scrape (ignore cache)')
    live_parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # Validate mutually exclusive options
    if args.nst_only and args.moneypuck_only:
        logger.error("Cannot use --nst-only and --moneypuck-only together")
        sys.exit(1)
    
    # Execute command
    if args.command == 'scrape':
        success = scrape_game(
            args.game_id,
            nst_only=args.nst_only,
            moneypuck_only=args.moneypuck_only,
            force=args.force,
            verbose=args.verbose
        )
    elif args.command == 'scrape-date':
        success = scrape_games_for_date(
            args.date,
            nst_only=args.nst_only,
            moneypuck_only=args.moneypuck_only,
            force=args.force,
            verbose=args.verbose
        )
    elif args.command == 'scrape-live':
        success = scrape_live_games(
            nst_only=args.nst_only,
            moneypuck_only=args.moneypuck_only,
            force=args.force,
            verbose=args.verbose
        )
    else:
        parser.print_help()
        sys.exit(1)
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
