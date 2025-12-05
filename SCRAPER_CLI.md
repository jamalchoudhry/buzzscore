# Manual Scraper CLI

The manual scraper CLI allows you to manually trigger data scraping for NHL games. This is useful for testing, backfilling missed games, and troubleshooting.

## Usage

### Via Python Module

```bash
python3 -m puckiq_api.cli <command> [options]
```

### Via BuzzScore Script

```bash
./hotmob <command> [options]
```

## Commands

### Scrape Single Game

Scrape data for a single game by game ID:

```bash
# Scrape both NST and Moneypuck
./hotmob scrape 2025020353

# Scrape only NST data
./hotmob scrape 2025020353 --nst-only

# Scrape only Moneypuck data
./hotmob scrape 2025020353 --moneypuck-only

# Force re-scrape (ignore cache)
./hotmob scrape 2025020353 --force

# Verbose output
./hotmob scrape 2025020353 --verbose
```

### Scrape by Date

Scrape all games from a specific date:

```bash
# Scrape all games from a date
./hotmob scrape-date 2025-11-24

# With options
./hotmob scrape-date 2025-11-24 --nst-only --force
```

### Scrape Live Games

Scrape all currently live games:

```bash
# Scrape all live games
./hotmob scrape-live

# With options
./hotmob scrape-live --moneypuck-only --verbose
```

## Options

- `--nst-only`: Scrape only NST (Natural Stat Trick) data, skip Moneypuck
- `--moneypuck-only`: Scrape only Moneypuck data, skip NST
- `--force`: Force re-scrape even if data is already cached
- `--verbose` or `-v`: Enable verbose logging with detailed output

## Examples

```bash
# Test scraping a finished game
./hotmob scrape 20347 --nst-only

# Backfill all games from yesterday
./hotmob scrape-date 2025-11-24

# Force re-scrape a game to fix corrupted data
./hotmob scrape 2025020353 --force

# Scrape only Moneypuck for all live games
./hotmob scrape-live --moneypuck-only --verbose
```

## Output

The scraper will show:
- Progress for each game being scraped
- Success/failure status for each scrape
- Summary of total successes and failures
- Error messages if scraping fails

## Verification Scripts

### Complete Verification

Run the complete verification script to test all scraping and API functionality:

```bash
./verify_game_scraping.sh
```

This script will:
1. Find the Senators vs Kings game (or prompt for a game ID)
2. Scrape both NST and Moneypuck data
3. Verify all required files were created
4. Test API endpoints
5. Verify stats summary is populated
6. Provide a complete checklist

### Quick Scrape for Senators vs Kings

Find and scrape the Senators vs Kings game automatically:

```bash
./quick_scrape_ott_lak.sh
```

This will search for the next Senators vs Kings game in the next 7 days and scrape it.

## Notes

- Scraping respects rate limits (1 request per 5 seconds for Moneypuck)
- Cached data is used by default (use `--force` to bypass)
- NST scraping may take 30-60 seconds per game
- Moneypuck scraping may take 10-20 seconds per game
- Games without available data will show warnings but won't fail the command
- Verification scripts require the API server to be running for endpoint testing

