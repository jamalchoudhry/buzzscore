# BuzzScore Core

A clean, modular core for the BuzzScore application. This core provides a single source of truth for data types, fetching, and transformation logic.

## Structure

```
hotmob/
├── types/          # Canonical type definitions
├── api/            # Data fetching and normalization
├── transform/      # Pure transformation functions
└── hooks/          # React hooks for components
```

## Architecture

### Data Flow

```
Component → useGameStats hook → API functions → Transform utilities → Typed data
```

1. **Components** call `useGameStats(gameId)` hook
2. **Hook** calls `getGameStats()` and `getGameMeta()` API functions
3. **API functions** fetch from backend and normalize into canonical types
4. **Transform utilities** provide pure functions for data manipulation
5. **Components** receive clean, typed data

## Files Created

### Types (2 files, ~60 lines)
- `types/PlayerGameStats.ts` - Canonical player stats type
- `types/GameMeta.ts` - Game metadata type

### API Layer (2 files, ~80 lines)
- `api/getGameStats.ts` - Fetches and normalizes player stats
- `api/getGameMeta.ts` - Fetches and normalizes game metadata

### Transform Utilities (5 files, ~50 lines)
- `transform/groupByTeam.ts` - Groups players by team
- `transform/sortByRating.ts` - Sorts players by rating
- `transform/filterByTeam.ts` - Filters players by team
- `transform/toPlayerRating.ts` - Converts to legacy PlayerRating format
- `transform/index.ts` - Barrel export

### Hooks (1 file, ~60 lines)
- `hooks/useGameStats.ts` - React hook for game data

**Total: ~350 lines** (within 300-400 line target)

## Usage

```typescript
import { useGameStats } from '@/hotmob/hooks/useGameStats';
import { filterByTeam, sortByRating } from '@/hotmob/transform';

function MyComponent({ gameId }: { gameId: string }) {
  const { stats, meta, loading, error } = useGameStats(gameId);
  
  if (loading) return <div>Loading...</div>;
  if (error) return <div>Error: {error}</div>;
  
  const homeTeam = meta ? filterByTeam(stats, meta.homeTeam) : [];
  const topPlayers = sortByRating(stats).slice(0, 3);
  
  return <div>...</div>;
}
```

## Legacy Code

The following files are now considered legacy and can be safely ignored or deleted:

- Direct API calls in components (replaced by `useGameStats` hook)
- Manual data transformation in components (replaced by transform utilities)
- Mixed fetch/parse/render logic (now separated into core layers)

The existing `lib/api.ts` is still used by the core API layer as an adapter to the backend, but components should no longer call it directly.

## Benefits

1. **Single Source of Truth**: One canonical type (`PlayerGameStats`) for all player data
2. **Separation of Concerns**: Data fetching, transformation, and UI are cleanly separated
3. **Easy to Test**: Pure functions are easy to unit test
4. **Easy to Swap**: Can swap data sources (JSON, API, DB) by changing only the API layer
5. **Type Safety**: Full TypeScript coverage with no `any` types
6. **Small & Focused**: Each file has a single responsibility

