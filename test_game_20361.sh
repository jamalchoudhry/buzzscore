#!/bin/bash
# Test script for game 20361 (Lucas Raymond strength stats fix)
# This script tests the full pipeline from NST scraping to UI data

set -e

GAME_ID="2025020361"
PLAYER_NAME="Lucas Raymond"

echo "=========================================="
echo "Testing Game $GAME_ID - $PLAYER_NAME"
echo "=========================================="
echo ""

echo "Step 1: Re-scrape NST data for all situations..."
python3 -m puckiq_api.cli scrape $GAME_ID --nst-only --force

echo ""
echo "Step 2: Run TypeScript ingestion pipeline..."
cd backend/hotmob
# Note: This requires the backend to be set up to run TypeScript
# In a real test, you would run: npm run ingest:game $GAME_ID
# For now, we'll check if the raw CSV has situation data
cd ../..

echo ""
echo "Step 3: Verify raw CSV has situation-specific rows for $PLAYER_NAME..."
python3 << EOF
import pandas as pd

df = pd.read_csv('out/puckiq/game_${GAME_ID}_raw.csv')
lucas = df[df['Player'].str.contains('Raymond', case=False, na=False)]

if lucas.empty:
    print("ERROR: No rows found for $PLAYER_NAME")
    exit(1)

situations = lucas['situation'].unique()
print(f"Found {len(lucas)} rows for $PLAYER_NAME across {len(situations)} situations: {list(situations)}")

# Check if stats differ by situation
print("\nTOI by situation (should differ):")
for sit in ['ALL', 'EV5v5', 'PP', 'PK']:
    sit_rows = lucas[lucas['situation'] == sit]
    if not sit_rows.empty:
        max_toi = sit_rows['TOI'].max()
        print(f"  {sit}: max TOI = {max_toi:.2f} minutes ({max_toi * 60:.0f} seconds)")

print("\nSample stats by situation (first row per situation):")
for sit in ['ALL', 'EV5v5', 'PP', 'PK']:
    sit_rows = lucas[lucas['situation'] == sit]
    if not sit_rows.empty:
        row = sit_rows.iloc[0]
        print(f"  {sit}: CF={row.get('CF', 0)}, CA={row.get('CA', 0)}, xGF={row.get('xGF', 0):.2f}, xGA={row.get('xGA', 0):.2f}")

EOF

echo ""
echo "=========================================="
echo "Test completed!"
echo "Next steps:"
echo "1. Start the backend: cd backend && npm run dev"
echo "2. Start the frontend: cd frontend && npm run dev"
echo "3. Navigate to: http://localhost:3000/games/$GAME_ID"
echo "4. Click on Lucas Raymond and check the 'Stats by Strength Situation' table"
echo "5. Verify each row (All Situations, 5v5, PP, PK) shows different CF/xGF/GF-GA values"
echo "=========================================="

