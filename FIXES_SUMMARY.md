# Fixes Summary for Lucas Raymond Game 20361

## ✅ Completed Fixes

### 1. Fixed NST Situation-Specific Data Extraction

**Problem:** All situations (ALL, EV5v5, PP, PK) were returning identical stats.

**Root Cause:** NST's `sit=` parameter doesn't change server-rendered HTML. All situation tables are embedded in the HTML with different IDs (e.g., `tbDEToiall`, `tbDEToi5v5`, etc.), hidden/shown by JavaScript.

**Solution:** Updated `nst_game_scraper.py` to:
- Extract tables by their specific IDs (`tb{TEAM}oi{SIT}` pattern)
- Combine both teams' tables for each situation
- Verify different situations return different data

**Files Changed:**
- `nst_game_scraper.py`: Updated `scrape_game_players()` to extract tables by ID
- Added helper functions: `_get_team_abbrevs_from_html()`, `_extract_situation_table_ids()`
- Updated `scrape_game_players_by_situations()` with verification logging

**Verification:**
- Lucas Raymond TOI: ALL=21.55, EV5v5=13.3, PP=4.3, PK=0.633 minutes ✓
- Different CF/CA values per situation ✓

### 2. Fixed TOI Aggregation

**Problem:** TOI was showing 64.65 minutes total and 21.55 for all strengths (EV/PP/PK).

**Root Cause:** TOI aggregation logic was reading wrong fields from situation partials.

**Solution:** Updated `mergePlayerParts.ts` to:
- Read `icetime.total` from each situation's partial (which contains TOI for that situation)
- Assign EV/PP/PK TOI directly from their respective situation partials
- Use ALL situation's total as authoritative when available

**Files Changed:**
- `backend/hotmob/merge/mergePlayerParts.ts`: Fixed TOI aggregation logic

**Expected Results:**
- Total TOI ≈ 21.5 minutes (from ALL situation)
- EV TOI ≈ 13.3 minutes (from EV5v5 situation)
- PP TOI ≈ 4.3 minutes (from PP situation)
- PK TOI ≈ 0.633 minutes (from PK situation)

### 3. Fixed NHL API Stats Merge

**Problem:** "FROM NHL API" block showed all zeros (Goals=0, Assists=0, etc.) for Lucas Raymond.

**Root Cause:** New NHL API (`api-web.nhle.com`) has stats directly on player object, not nested. The fetcher wasn't extracting them correctly.

**Solution:** Updated `fetchNhlGame.ts` to:
- Extract stats from top-level player object fields (`goals`, `assists`, `points`, `hits`, etc.)
- Structure them correctly for the mapper as `stats.skaterStats`
- Handle the new API format's field names (`sog` for shots, `toi` for time on ice)

**Files Changed:**
- `backend/hotmob/fetchers/fetchNhlGame.ts`: Updated `transformPlayers()` to extract top-level stats

**Expected Results for Lucas Raymond:**
- Goals: 0 ✓
- Assists: 1 ✓
- Points: 1 ✓
- Hits: 1 ✓
- Blocked Shots: 1 ✓
- TOI: 21:33 ✓

## Next Steps: End-to-End Testing

1. Re-scrape NST data for game 20361
2. Run ingestion pipeline
3. Verify final JSON output
4. Check UI rendering

## Testing Commands

```bash
# Re-scrape NST data
python3 -m puckiq_api.cli scrape 2025020361 --nst-only --force

# Run ingestion (if using TypeScript/Node.js)
# This should be triggered automatically or via your backend API

# Check final output
cat frontend/data/games/2025020361.stats.json | jq '.[] | select(.name | test("Raymond"; "i"))'
```

