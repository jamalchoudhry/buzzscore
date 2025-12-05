# BuzzScore Backend Ingestion Layer

A modular TypeScript backend for fetching, cleaning, merging, and storing hockey game data from multiple sources (NST, MoneyPuck, NHL API).

## Structure

```
backend/hotmob/
├── types/          # Raw data types and merged game type
├── fetchers/       # Fetch raw data from external APIs
├── mappers/        # Convert raw data to partial PlayerGameStats
├── merge/          # Merge partials into complete objects
├── store/          # Save/load JSON files
└── jobs/           # Orchestration (ingestGame)
```

## Data Flow

```
External APIs → Fetchers → Mappers → Merge → Store (JSON) → Frontend API Routes → Frontend
```

1. **Fetchers** fetch raw data from NST, MoneyPuck, NHL API
2. **Mappers** convert each source to partial `PlayerGameStats`
3. **Merge** combines partials into complete `PlayerGameStats[]`
4. **Store** saves merged data to JSON files under `data/games/`
5. **Frontend API routes** serve JSON files to frontend
6. **Frontend** loads data via `getGameStats()` and `getGameMeta()`

## Files Created

### Types (4 files)
- `types/RawNstRow.ts` - NST raw data structure
- `types/RawMoneypuckRow.ts` - MoneyPuck raw data structure
- `types/RawNhlGame.ts` - NHL API raw data structure
- `types/MergedGame.ts` - Final merged game structure

### Fetchers (3 files)
- `fetchers/fetchNstGame.ts` - Fetch from Natural Stat Trick (stubbed)
- `fetchers/fetchMoneypuckGame.ts` - Fetch from MoneyPuck (stubbed)
- `fetchers/fetchNhlGame.ts` - Fetch from NHL API (stubbed)

### Mappers (3 files)
- `mappers/mapNstToPartialPlayer.ts` - Convert NST row to partial
- `mappers/mapMoneypuckToPartialPlayer.ts` - Convert MP row to partial
- `mappers/mapNhlToPartialPlayer.ts` - Convert NHL player to partial

### Merge (2 files)
- `merge/mergePlayerParts.ts` - Merge partials into complete PlayerGameStats
- `merge/mergeGameMeta.ts` - Build GameMeta from NHL data

### Store (1 file)
- `store/saveGameToJson.ts` - Save merged game to JSON files

### Jobs (1 file)
- `jobs/ingestGame.ts` - Orchestrate complete ingestion pipeline

### Frontend API Routes (2 files)
- `frontend/app/api/games/[gameId]/stats/route.ts` - Serve stats JSON
- `frontend/app/api/games/[gameId]/meta/route.ts` - Serve meta JSON

**Total: ~686 lines** (slightly over target, but includes complete structure)

## Usage

### Ingest a Game

```typescript
import { ingestGame } from './backend/hotmob/jobs/ingestGame';

// Ingest game 2025020359
const merged = await ingestGame('2025020359');
console.log(`Ingested ${merged.stats.length} players`);
```

This will:
1. Fetch from all sources
2. Map to partials
3. Merge into complete stats
4. Save to `data/games/2025020359.stats.json` and `data/games/2025020359.meta.json`

### Frontend Loads Data

The frontend automatically loads from JSON via API routes:

```typescript
import { useGameStats } from '@/hotmob/hooks/useGameStats';

// In a component
const { stats, meta, loading } = useGameStats('2025020359');
```

## What's Stubbed/TODO

### Fetchers (Need Implementation)

1. **`fetchNstGame.ts`**
   - TODO: Integrate with existing NST scraper (`nst_game_scraper.py` or equivalent)
   - Currently returns empty array

2. **`fetchMoneypuckGame.ts`**
   - TODO: Integrate with existing MoneyPuck scraper (`moneypuck_scraper.py` or equivalent)
   - Currently returns empty array

3. **`fetchNhlGame.ts`**
   - TODO: Integrate with existing NHL API client (`puckiq_api.nhl_client` or equivalent)
   - Currently returns null

### Mappers (May Need Refinement)

- Field mappings are defined but may need adjustment based on actual API responses
- TOI parsing handles both number and string formats
- Position mapping may need validation

### Merge Logic (May Need Enhancement)

- Player matching uses `name_team` key - may need more sophisticated matching
- Priority order: NST > MoneyPuck > NHL for on-ice stats
- Rating calculation is stubbed (set to 0) - needs integration with rating system

### Additional TODOs

- Add ESPN data source if needed
- Add error handling for partial failures (e.g., if NST fails but NHL succeeds)
- Add validation for merged data
- Add rating calculation integration
- Consider caching/refresh logic for JSON files

## Integration Points

To complete the implementation:

1. **NST Integration**: Call existing Python scraper or create TypeScript equivalent
2. **MoneyPuck Integration**: Call existing Python scraper or create TypeScript equivalent
3. **NHL Integration**: Use existing `puckiq_api.nhl_client` or create TypeScript wrapper
4. **Rating System**: Integrate with existing rating calculation logic
5. **Player Matching**: Improve player matching algorithm (fuzzy matching, ID-based, etc.)

## File Locations

- **JSON Storage**: `data/games/{gameId}.stats.json` and `data/games/{gameId}.meta.json`
- **Frontend API**: `frontend/app/api/games/[gameId]/stats/route.ts` and `meta/route.ts`
- **Backend Core**: `backend/hotmob/`

