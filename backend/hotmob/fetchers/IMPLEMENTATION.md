# fetchNstGame.ts Implementation Summary

## Overview

`fetchNstGame.ts` reads cleaned NST CSV files from the Python scraper pipeline and converts them into `RawNstRow[]` format for the BuzzScore ingestion system.

## Implementation Details

### Dependencies
- `csv-parse/sync` - For parsing CSV files
- `fs/promises` - For reading files asynchronously
- `path` - For constructing file paths

### File Location
- **CSV Path**: `out/puckiq/game_{nstGameId}_raw.csv`
- **Example**: `out/puckiq/game_20349_raw.csv` for NHL game ID `2025020349`

### Game ID Conversion
- **Input**: Full NHL game ID (e.g., `"2025020349"`) or NST game ID (e.g., `"20349"`)
- **Processing**: Extracts last 5 digits using `gameId.slice(-5)`
- **Result**: NST game ID used for CSV filename

### TOI Conversion
- **CSV Format**: Float minutes (e.g., `14.5` = 14 minutes 30 seconds)
- **RawNstRow Format**: Integer seconds (e.g., `870` = 14 minutes 30 seconds)
- **Conversion**: `Math.round(minutes * 60)`

### Column Mappings

#### Required Fields
- `Player` / `Player Name` / `Name` → `playerName`
- `Team` / `Tm` → `team`
- `Position` / `Pos` → `position`
- `TOI` → `toi` (converted from minutes to seconds)
- `CF` → `cf`
- `CA` → `ca`
- `xGF` / `xG_For` → `xgf`
- `xGA` / `xG_Against` → `xga`
- `GF` → `gf`
- `GA` → `ga`
- `Goals` / `G` → `goals`
- `Assists` / `A` → `assists`
- `Shots` / `S` → `shots`

#### Optional Fields (included if present in CSV)
- `FF`, `FA` → `ff`, `fa`
- `SF`, `SA` → `sf`, `sa`
- `SCF`, `SCA` → `scf`, `sca`
- `HDCF`, `HDCA` → `hdcf`, `hdca`
- `CF%` / `CF_Percent` → `cfPercent`
- `xGF%` / `xGF_Percent` → `xgfPercent`
- `FF%` / `FF_Percent` → `ffPercent`
- `SF%` / `SF_Percent` → `sfPercent`
- `GF%` / `GF_Percent` → `gfPercent`
- `SCF%` / `SCF_Percent` → `scfPercent`
- `HDCF%` / `HDCF_Percent` → `hdcfPercent`
- `PDO` → `pdo`

### Type Safety
- All numeric fields use `toNumber()` helper to safely convert strings/numbers
- Handles edge cases: `null`, `undefined`, empty strings, percentages with `%` symbol
- Returns `0` for invalid/missing numeric values (prevents NaN)

### Error Handling
- **File not found**: Returns empty array `[]` (allows ingestion to proceed with other sources)
- **Parse errors**: Logs error and returns empty array
- **Empty CSV**: Logs warning and returns empty array
- **Invalid rows**: Filtered out (must have both `playerName` and `team`)

### Integration
- Called by `ingestGame()` in `backend/hotmob/jobs/ingestGame.ts`
- Passes full NHL game ID (e.g., `"2025020349"`)
- Returns `RawNstRow[]` ready for `mapNstRowToOnIceOrIndividual()`

## Assumptions

1. **CSV Format**: Files are already cleaned by Python's `clean_nst_raw_csv()` function
   - Column names are normalized
   - TOI is in float minutes format
   - Stat columns are numeric (or numeric strings)

2. **Column Headers**: Uses case-sensitive matching first, then falls back to lowercase variants
   - Primary: `Player`, `Team`, `Position`, `TOI`, `CF`, `CA`, etc.
   - Fallbacks: `player`, `team`, `position`, `toi`, `cf`, `ca`, etc.

3. **TOI Format**: Assumes CSV has TOI as float minutes (not "mm:ss" string)
   - If CSV still has "mm:ss" format, conversion will fail gracefully (returns 0)

4. **Multiple Rows**: The CSV may contain multiple rows per player
   - This is handled by `mapNstRowToOnIceOrIndividual()` which classifies rows as on-ice vs individual
   - The ingest job then groups and selects the best row per player

## Testing

To test the implementation:

```typescript
import { fetchNstGame } from './backend/hotmob/fetchers/fetchNstGame';

// Test with a game that has been scraped
const rows = await fetchNstGame('2025020349');
console.log(`Loaded ${rows.length} rows`);
console.log('Sample row:', rows[0]);
```

Expected output:
- Logs: `[fetchNstGame] Loaded X rows from CSV for gameId=2025020349 (NST id=20349)`
- Returns array of `RawNstRow` objects with all fields properly typed

