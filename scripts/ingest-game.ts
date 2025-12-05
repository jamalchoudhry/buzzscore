#!/usr/bin/env tsx
/**
 * Direct ingestion script for a game.
 * Usage: tsx scripts/ingest-game.ts <gameId>
 */

import { ingestGame } from '../backend/hotmob/jobs/ingestGame';

const gameId = process.argv[2];

if (!gameId) {
  console.error('Usage: tsx scripts/ingest-game.ts <gameId>');
  console.error('Example: tsx scripts/ingest-game.ts 2025020402');
  process.exit(1);
}

async function main() {
  console.log(`Starting ingestion for game ${gameId}...\n`);
  
  try {
    const merged = await ingestGame(gameId);
    
    console.log(`\n✅ Ingestion complete!`);
    console.log(`   Players: ${merged.stats.length}`);
    console.log(`   Teams: ${merged.meta.awayTeam} @ ${merged.meta.homeTeam}`);
    console.log(`   Score: ${merged.meta.awayScore} - ${merged.meta.homeScore}`);
    console.log(`\n   Stats saved to: data/games/${gameId}.stats.json`);
    console.log(`   Meta saved to: data/games/${gameId}.meta.json`);
    
    // Show a sample player
    if (merged.stats.length > 0) {
      const sample = merged.stats[0];
      console.log(`\n   Sample player: ${sample.name} (${sample.team}, ${sample.position})`);
      console.log(`     TOI: ${sample.icetime.total.toFixed(2)} min`);
      console.log(`     Situations: ${Object.keys(sample.onIceByStrength || {}).join(', ')}`);
    }
  } catch (error: any) {
    console.error(`\n❌ Ingestion failed:`, error?.message || error);
    if (error?.stack) {
      console.error(error.stack);
    }
    process.exit(1);
  }
}

main();

