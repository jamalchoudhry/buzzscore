# SF/SA/TOI Tracking Changes Summary

## Changes Made

### 1. Transform Level (`frontend/hotmob/transform/playerGameStatsToPlayerStats.ts`)

**Added TOI breakdown by strength:**
- Added `toiEv`, `toiPp`, `toiPk` to the `nst` object in the transform
- Added `toi` field to each strength situation in `UiStrengthStats`
- Enhanced `withPercents` helper to calculate SF% if not already provided
- Associated TOI values with each strength situation:
  - All Situations → `icetime.total`
  - 5v5 → `icetime.ev`
  - PP → `icetime.pp`
  - PK → `icetime.pk`

### 2. Type Definitions (`frontend/types/index.ts`)

**Updated `PlayerStats.nst` interface:**
- Added `toiEv?: number` - Even strength TOI in minutes
- Added `toiPp?: number` - Power play TOI in minutes
- Added `toiPk?: number` - Penalty kill TOI in minutes

**Updated `UiStrengthStats` type:**
- Added `toi?: number` to each strength situation for per-situation TOI display

### 3. UI Component (`frontend/components/PlayerInfoCard.tsx`)

**Enhanced "From NST" column:**
- Added TOI breakdown display showing:
  - Total TOI
  - EV TOI (indented sub-item)
  - PP TOI (indented sub-item)
  - PK TOI (indented sub-item)
- Added SF/SA display showing raw values (e.g., "16/6")

**Enhanced "Stats by Strength Situation" table:**
- Added **TOI** column showing time on ice for each strength situation
- Added **SF%** column showing shots for percentage
- Added **SF/SA** column showing shots for and shots against (e.g., "16/6")
- Table now includes 9 columns:
  1. Situation
  2. TOI (MM:SS format)
  3. CF%
  4. xGF%
  5. SF%
  6. SF/SA
  7. GF-GA
  8. CF
  9. xGF

## Data Flow

1. **Ingestion Level**: SF/SA are already captured from NST and stored in `OnIceStats` per strength situation
2. **Transform Level**: 
   - SF% is calculated if not already provided
   - TOI values from `icetime` are associated with each strength situation
   - All data is passed through to UI types
3. **Frontend Level**: 
   - TOI breakdown displayed in NST column
   - SF/SA displayed in NST column
   - Full strength situation table with TOI, SF%, SF/SA per situation

## Example Display

**From NST Column:**
```
TOI (Total): 19.48
  EV: 14.67
  PP: 1.30
  PK: 1.82
SF%: 72.7%
SF: 16/6
```

**Stats by Strength Situation Table:**
```
Situation      | TOI    | CF%  | xGF% | SF%  | SF/SA | GF-GA | CF    | xGF
All Situations | 19:29  | 58.1 | 83.9 | 72.7 | 16/6  | 3-0   | 18/13 | 2.60/0.50
5v5            | 14:40  | 47.4 | 44.0 | 52.6 | 9/10  | 1-0   | 9/10  | 0.22/0.28
PP             | 1:18   | 100  | 100  | 100  | 4/0   | 1-0   | 4/0   | 0.37/0.00
PK             | 1:49   | 0.0  | 0.0  | 0.0  | 0/3   | 0-0   | 0/3   | 0.00/0.22
```

## Testing

All changes preserve existing functionality:
- ✅ SF/SA data was already in the data structures
- ✅ SF% calculation added/verified in transform
- ✅ TOI breakdown added to transform and UI
- ✅ No breaking changes to existing displays
- ✅ Type safety maintained throughout

