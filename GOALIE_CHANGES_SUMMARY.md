# Goalie Source Changes Summary

## Changes Made

### 1. Filter Goalies from NST Processing
**File**: `backend/hotmob/filter/filterRawNstRows.ts`
- Added import for `normalizePosition` utility
- Added filter to exclude goalies (position === 'G') from NST processing
- Goalies are now sourced from MoneyPuck/NHL instead of NST

### 2. Add Goalies from NHL/MP as Standalone Players
**File**: `backend/hotmob/jobs/ingestGame.ts`
- Added import for `normalizePosition` utility
- Added logic to identify goalies from NHL partials (position === 'G')
- Added goalies to playerMap even if they don't exist in NST data
- Matches MoneyPuck data to goalies when available
- Logs goalies added from NHL/MP sources

### 3. Fixed Type Errors
**File**: `backend/hotmob/mappers/mapNhlToPartialPlayer.ts`
- Fixed property access for skaterStats (removed non-existent properties)
- Fixed TOI extraction for both skaters and goalies
- Fixed legacy function type issues

**File**: `backend/hotmob/merge/mergePlayerParts.ts`
- Removed non-existent `headshotUrl` property

## How It Works

1. **NST Scraping**: Goalies are filtered out during NST row filtering
2. **NHL/MP Processing**: Goalies are identified from NHL API data (position === 'G')
3. **PlayerMap Building**: Goalies are added to playerMap as standalone entries with:
   - No NST data (null for all NST fields)
   - NHL data (primary source)
   - MoneyPuck data (if available, matched by name)
4. **Merging**: `mergePlayerParts` handles goalies without NST data by:
   - Using NHL for identity fields (name, team, position, playerId)
   - Using NHL for TOI and individual stats
   - Using MoneyPuck for advanced stats (xG, etc.) if available
   - Empty `onIceByStrength` (goalies don't have situation-specific on-ice stats)

## Testing

To verify goalies are working:
1. Re-run ingestion for game 2025020402 (Islanders vs Capitals)
2. Check that goalies appear in the final stats JSON
3. Verify goalies have:
   - Correct position (G)
   - TOI from NHL API
   - Individual stats from NHL API
   - No NST situation-specific stats (expected for goalies)

