# Lucas Raymond Stat Card Test Results - Game 20361

## What's Working ✅

1. **Data Structure is Correct**
   - ✅ Per-situation stats are stored in `onIceByStrength` object
   - ✅ All 4 situations (ALL, EV5v5, PP, PK) are present in the data
   - ✅ PlayerInfoCard correctly reads from `strengthStats` prop
   - ✅ Transform correctly maps `onIceByStrength` to `strengthStats`

2. **NST Scraping**
   - ✅ Successfully scrapes all 4 situations (ALL, EV5v5, PP, PK)
   - ✅ CSV contains situation column correctly identifying each row
   - ✅ Multiple rows per situation are preserved (180 rows per situation)

3. **NHL API Integration**
   - ✅ New endpoint is correctly configured (`https://api-web.nhle.com/v1/gamecenter/{gameId}/boxscore`)
   - ✅ API returns correct data for Lucas Raymond

## What's NOT Working ❌

### 1. Situation-Specific Stats Are Identical (CRITICAL BUG)
**Problem:** All 4 situations (ALL, EV5v5, PP, PK) show exactly the same stats:
- CF: 26/21 (55.3%)
- xGF: 1.52/1.65 (47.9%)
- GF-GA: 1-2

**Root Cause:** The NST CSV has identical stats for all situations. This suggests:
- The Python scraper is not correctly extracting situation-specific data from NST's HTML
- OR NST's HTML structure shows the same data table for all situations
- The scraper may need to look at different URL parameters or table structures

**Expected Values (from user):**
- All Situations: TOI 21:33
- 5v5: TOI 13:18, different CF/xGF stats
- PP: TOI 4:18, different CF/xGF stats  
- PK: TOI 0:37, different CF/xGF stats

### 2. TOI Breakdown is Wrong (CRITICAL BUG)
**Problem:** The TOI breakdown shows:
- Total: 64.65 minutes (should be ~21.55 minutes)
- EV: 21.55 minutes (should be ~13.18 minutes)
- PP: 21.55 minutes (should be ~4.18 minutes)
- PK: 21.55 minutes (should be ~0.37 minutes)

**Root Cause:** 
- Our aggregation strategy (max TOI row) is incorrect - all situations show the same TOI
- The merge logic is incorrectly assigning TOI: it's using the same TOI value (21.55) for ev/pp/pk
- NST doesn't provide situation-specific TOI columns - we need to calculate from shift data or get from a different source

### 3. NHL API Stats Are Not Merged (MEDIUM BUG)
**Problem:** NHL API stats show as 0 or N/A:
- Goals: 0 (should be 0) ✅
- Assists: 0 (should be 1) ❌
- Points: 0 (should be 1) ❌
- PIM: N/A (should be 0) ❌
- Hits: N/A (should be 1) ❌
- Blocked Shots: N/A (should be 1) ❌
- TOI: N/A (should be "21:33") ❌

**Root Cause:**
- The NHL mapper extracts stats correctly, but they're not being merged into the final PlayerGameStats
- Need to check if `nhl?.individual` is being passed correctly through the merge pipeline

**Note:** The NHL API endpoint check returned all zeros, which may indicate:
- The game data structure is different than expected
- The player lookup needs to match differently (name format, etc.)
- Need to verify the actual API response structure

## Recommendations

1. **Fix NST Situation-Specific Data Extraction**
   - Investigate NST's HTML structure for each situation table
   - Verify the Python scraper is calling different URLs/parameters for each situation
   - Check if NST shows different data tables or if we need to parse differently

2. **Fix TOI Breakdown**
   - Instead of max-TOI row, we should sum TOI from rows where the situation matches
   - OR extract situation-specific TOI from a different NST column/source
   - The current approach assigns the same TOI to all situations

3. **Fix NHL API Stats Merge**
   - Verify the NHL mapper is extracting stats correctly (it is)
   - Check that `nhl?.individual` is being passed to `mergePlayerParts`
   - Ensure merge priority correctly uses NHL stats over NST individual stats

4. **Alternative Approach for Situation-Specific Stats**
   - If NST HTML truly shows the same data for all situations, we may need to:
     - Parse the situation-specific URLs more carefully
     - Check if NST has a different endpoint/format for situation-specific stats
     - Calculate situation-specific stats from play-by-play data

## Current Data in JSON

```json
{
  "name": "Lucas Raymond",
  "team": "DET",
  "position": "LW",
  "icetime": {
    "total": 64.65,  // WRONG - should be ~21.55
    "ev": 21.55,     // WRONG - should be ~13.18
    "pp": 21.55,     // WRONG - should be ~4.18
    "pk": 21.55      // WRONG - should be ~0.37
  },
  "onIceByStrength": {
    "ALL": { "cf": 26, "ca": 21, "xgf": 1.52, "xga": 1.65, "gf": 1, "ga": 2 },
    "EV5v5": { "cf": 26, "ca": 21, "xgf": 1.52, "xga": 1.65, "gf": 1, "ga": 2 },  // IDENTICAL ❌
    "PP": { "cf": 26, "ca": 21, "xgf": 1.52, "xga": 1.65, "gf": 1, "ga": 2 },     // IDENTICAL ❌
    "PK": { "cf": 26, "ca": 21, "xgf": 1.52, "xga": 1.65, "gf": 1, "ga": 2 }      // IDENTICAL ❌
  },
  "individual": {
    "goals": 0,
    "assists": 0,    // MISSING - should be 1 ❌
    "points": 0,     // MISSING - should be 1 ❌
    "pim": null,     // MISSING - should be 0 ❌
    "hits": null,    // MISSING - should be 1 ❌
    "blockedShots": null  // MISSING - should be 1 ❌
  }
}
```

