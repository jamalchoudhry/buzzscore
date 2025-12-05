# ChatGPT Prompt: Improve Goalie Stats Scraping from NHL API and MoneyPuck

Copy and paste this prompt into ChatGPT to get instructions for improving goalie stats scraping:

---

You are an expert Python + TypeScript engineer working on an NHL stats project. I need to improve how goalie statistics are scraped and merged from the NHL API and MoneyPuck.

## Current State

**Goalies are currently handled as follows:**
1. **NST (Natural Stat Trick)**: Goalies are explicitly filtered out during NST ingestion. The filter at `backend/hotmob/filter/filterRawNstRows.ts` excludes any player with `position === 'G'`.
2. **NHL API**: Goalies are identified from NHL boxscore data where `position === 'G'` or `normalizePosition(position) === 'G'`. They are added to the `playerMap` in `backend/hotmob/jobs/ingestGame.ts` around line 378-418.
3. **MoneyPuck**: Goalie data is matched to NHL goalies by name in the same section (line 393).
4. **Merge**: Goalies are merged using `mergePlayerParts.ts`, which handles null NST data by falling back to NHL/MoneyPuck.

**Current NHL API endpoint:**
- `GET https://api-web.nhle.com/v1/gamecenter/{gameId}/boxscore`
- Goalie stats are in the `players` array with `position.id === 'G'`
- Each goalie has a `stats.goalieStats` object with:
  - `timeOnIce`: TOI in "MM:SS" format
  - `shots`: Shots faced
  - `saves`: Saves made
  - `savePercentage`: Save percentage
  - `powerPlaySaves`: PP saves
  - `powerPlayShotsAgainst`: PP shots faced
  - `shortHandedSaves`: PK saves
  - `shortHandedShotsAgainst`: PK shots faced
  - `evenSaves`: Even strength saves
  - `evenShotsAgainst`: Even strength shots faced
  - `decision`: Win/Loss decision
  - `goalsAgainst`: Goals allowed

**Current MoneyPuck endpoint:**
- Uses `puckiq_api/fetchers/fetchMoneypuckGame.ts`
- Goalie stats include advanced metrics like xG, high-danger saves, etc.

## Issues to Fix

1. **NHL API Goalie Stats Extraction**: 
   - Verify that all relevant goalie stats are being extracted from the NHL boxscore endpoint
   - Ensure TOI is correctly parsed from "MM:SS" format
   - Extract and store strength-specific stats (EV, PP, PK saves/shots)

2. **MoneyPuck Goalie Matching**:
   - Improve name matching logic for goalies (goalies often have unique name formats)
   - Verify that all MoneyPuck goalie metrics are being captured
   - Handle cases where MoneyPuck goalie data exists but NHL goalie data doesn't (or vice versa)

3. **Data Structure**:
   - Ensure goalie-specific stats are properly stored in `PlayerGameStats` type
   - Goalies should have:
     - Individual stats: saves, shotsAgainst, savePercentage, goalsAgainst, TOI breakdown (EV/PP/PK)
     - Advanced stats from MoneyPuck: xG against, high-danger saves, expected save percentage, etc.
   - Goalies should NOT have on-ice stats (CF, xGF, etc.) since those don't apply

4. **Merge Logic**:
   - Update `mergePlayerParts.ts` to properly prioritize NHL vs MoneyPuck for goalie-specific fields
   - Ensure goalie TOI breakdown (EV/PP/PK) comes from NHL API's strength-specific stats
   - Merge MoneyPuck advanced metrics without overwriting NHL's primary stats

5. **Frontend Display**:
   - Update `PlayerInfoCard.tsx` to display goalie-specific stats appropriately
   - Goalies should show: Saves, Shots Against, Save %, Goals Against, TOI (with EV/PP/PK breakdown)
   - MoneyPuck section should show: xGA (expected goals against), xSV% (expected save %), high-danger saves, etc.
   - Skip on-ice stats (CF%, xGF%, etc.) for goalies or mark as N/A

## Files to Review/Modify

**Backend:**
- `backend/hotmob/fetchers/fetchNhlGame.ts` - NHL API fetching and transformation
- `backend/hotmob/mappers/mapNhlToPartialPlayer.ts` - NHL data → partial mapping
- `backend/hotmob/fetchers/fetchMoneypuckGame.ts` - MoneyPuck fetching
- `backend/hotmob/mappers/mapMoneypuckToPartialPlayer.ts` - MoneyPuck data → partial mapping
- `backend/hotmob/merge/mergePlayerParts.ts` - Merging logic for goalies
- `backend/hotmob/jobs/ingestGame.ts` - Goalie addition logic (lines 378-418)
- `backend/hotmob/filter/filterRawNstRows.ts` - Goalie filtering (should remain filtering goalies out)

**Frontend:**
- `frontend/hotmob/types/PlayerGameStats.ts` - Type definitions (ensure goalie-specific fields exist)
- `frontend/hotmob/transform/playerGameStatsToPlayerStats.ts` - Transform for UI
- `frontend/components/PlayerInfoCard.tsx` - Goalie-specific UI rendering

## Expected Outcome

After your changes:
1. Goalies should be properly identified from NHL API boxscore data
2. All NHL goalie stats should be extracted and stored (saves, shots against, TOI breakdown, etc.)
3. MoneyPuck goalie data should be correctly matched and merged
4. Goalie-specific stats should be displayed appropriately in the UI (no on-ice stats shown)
5. TOI breakdown should show EV/PP/PK time from NHL API
6. Advanced MoneyPuck metrics should be displayed in the "From MP" section

## Testing

Test with game 2025020405 (Ottawa Senators @ Dallas Stars) which should have goalies:
- DAL: C. DeSmith (starter) and J. Oettinger (backup)
- OTT: L. Ullmark (starter) and L. Meriläinen (backup)

Verify:
- All 4 goalies appear in the final stats JSON
- Starter goalies have meaningful TOI (≈60 minutes)
- Backup goalies have TOI ≈ 0 (or their actual time if they played)
- NHL stats (saves, shots, save %) are correct
- MoneyPuck advanced stats are populated if available

---

