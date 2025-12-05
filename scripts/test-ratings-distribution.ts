#!/usr/bin/env tsx
/**
 * Test script to analyze rating distributions across games.
 * 
 * Usage:
 *   tsx scripts/test-ratings-distribution.ts [gameId1] [gameId2] ...
 * 
 * If no gameIds provided, analyzes all games in data/games/
 */

import { readFileSync, readdirSync } from 'fs';
import { join } from 'path';

interface PlayerGameStats {
  position: string;
  rating: number;
  name: string;
}

function analyzeRatings(players: PlayerGameStats[], positionFilter?: string) {
  const filtered = positionFilter
    ? players.filter(p => {
        const pos = (p.position || '').toUpperCase();
        if (positionFilter === 'D') {
          return pos === 'D' || pos === 'LD' || pos === 'RD';
        }
        if (positionFilter === 'F') {
          return pos === 'C' || pos === 'LW' || pos === 'RW' || pos === 'F';
        }
        return pos === positionFilter;
      })
    : players;

  if (filtered.length === 0) {
    console.log(`  No ${positionFilter || 'players'} found`);
    return;
  }

  const ratings = filtered.map(p => p.rating).filter(r => typeof r === 'number');
  if (ratings.length === 0) {
    console.log(`  No valid ratings found`);
    return;
  }

  const sorted = [...ratings].sort((a, b) => a - b);
  const min = sorted[0];
  const max = sorted[sorted.length - 1];
  const mean = ratings.reduce((a, b) => a + b, 0) / ratings.length;
  const variance =
    ratings.reduce((sum, r) => sum + Math.pow(r - mean, 2), 0) / ratings.length;
  const stdDev = Math.sqrt(variance);

  // Percentiles
  const p25 = sorted[Math.floor(sorted.length * 0.25)];
  const p50 = sorted[Math.floor(sorted.length * 0.5)];
  const p75 = sorted[Math.floor(sorted.length * 0.75)];
  const p90 = sorted[Math.floor(sorted.length * 0.9)];
  const p95 = sorted[Math.floor(sorted.length * 0.95)];

  console.log(`  Count: ${ratings.length}`);
  console.log(`  Min: ${min.toFixed(2)}`);
  console.log(`  Max: ${max.toFixed(2)}`);
  console.log(`  Mean: ${mean.toFixed(2)}`);
  console.log(`  StdDev: ${stdDev.toFixed(2)}`);
  console.log(`  P25: ${p25.toFixed(2)}, P50: ${p50.toFixed(2)}, P75: ${p75.toFixed(2)}`);
  console.log(`  P90: ${p90.toFixed(2)}, P95: ${p95.toFixed(2)}`);

  // Show extreme examples
  const lowest = filtered
    .filter(p => typeof p.rating === 'number')
    .sort((a, b) => a.rating - b.rating)
    .slice(0, 3);
  const highest = filtered
    .filter(p => typeof p.rating === 'number')
    .sort((a, b) => b.rating - a.rating)
    .slice(0, 3);

  console.log(`  Lowest 3: ${lowest.map(p => `${p.name} (${p.rating.toFixed(2)})`).join(', ')}`);
  console.log(`  Highest 3: ${highest.map(p => `${p.name} (${p.rating.toFixed(2)})`).join(', ')}`);
}

function main() {
  const gameIds = process.argv.slice(2);
  const gamesDir = join(process.cwd(), 'data', 'games');

  let allPlayers: PlayerGameStats[] = [];

  if (gameIds.length > 0) {
    // Analyze specific games
    for (const gameId of gameIds) {
      const statsPath = join(gamesDir, `${gameId}.stats.json`);
      try {
        const content = readFileSync(statsPath, 'utf-8');
        const players: PlayerGameStats[] = JSON.parse(content);
        allPlayers.push(...players);
        console.log(`\n✅ Loaded game ${gameId}: ${players.length} players`);
      } catch (err: any) {
        console.error(`❌ Failed to load ${gameId}: ${err.message}`);
      }
    }
  } else {
    // Analyze all games
    try {
      const files = readdirSync(gamesDir).filter(f => f.endsWith('.stats.json'));
      console.log(`Found ${files.length} game files`);
      
      for (const file of files) {
        const gameId = file.replace('.stats.json', '');
        const statsPath = join(gamesDir, file);
        try {
          const content = readFileSync(statsPath, 'utf-8');
          const players: PlayerGameStats[] = JSON.parse(content);
          allPlayers.push(...players);
        } catch (err: any) {
          console.error(`Failed to load ${file}: ${err.message}`);
        }
      }
    } catch (err: any) {
      console.error(`Failed to read games directory: ${err.message}`);
      process.exit(1);
    }
  }

  if (allPlayers.length === 0) {
    console.error('No players found. Make sure games have been ingested.');
    process.exit(1);
  }

  console.log(`\n${'='.repeat(60)}`);
  console.log(`Rating Distribution Analysis`);
  console.log(`Total players: ${allPlayers.length}`);
  console.log(`${'='.repeat(60)}\n`);

  console.log('ALL PLAYERS:');
  analyzeRatings(allPlayers);
  console.log('\nFORWARDS:');
  analyzeRatings(allPlayers, 'F');
  console.log('\nDEFENCEMEN:');
  analyzeRatings(allPlayers, 'D');
  console.log('\nGOALIES:');
  analyzeRatings(allPlayers, 'G');

  // Sanity checks
  console.log(`\n${'='.repeat(60)}`);
  console.log('Sanity Checks:');
  console.log(`${'='.repeat(60)}`);

  const ratings = allPlayers.map(p => p.rating).filter(r => typeof r === 'number');
  const inRange35to75 = ratings.filter(r => r >= 3.5 && r <= 7.5).length;
  const above9 = ratings.filter(r => r >= 9).length;
  const below2 = ratings.filter(r => r < 2).length;
  const at0 = ratings.filter(r => r === 0).length;
  const at10 = ratings.filter(r => r === 10).length;

  console.log(`✅ Ratings in 3.5–7.5 range: ${inRange35to75} / ${ratings.length} (${((inRange35to75 / ratings.length) * 100).toFixed(1)}%)`);
  console.log(`✅ Ratings ≥ 9.0 (exceptional): ${above9} (${((above9 / ratings.length) * 100).toFixed(1)}%)`);
  console.log(`✅ Ratings < 2.0 (bad games): ${below2} (${((below2 / ratings.length) * 100).toFixed(1)}%)`);
  console.log(`⚠️  Ratings exactly 0: ${at0}`);
  console.log(`⚠️  Ratings exactly 10: ${at10}`);

  if (inRange35to75 / ratings.length < 0.5) {
    console.log(`\n⚠️  WARNING: Less than 50% of ratings fall in 3.5–7.5 range. Consider adjusting SCALE constants.`);
  }
  if (at0 > ratings.length * 0.05) {
    console.log(`\n⚠️  WARNING: More than 5% of ratings are exactly 0. Check for clamping issues.`);
  }
  if (at10 > ratings.length * 0.05) {
    console.log(`\n⚠️  WARNING: More than 5% of ratings are exactly 10. Consider reducing SCALE constants.`);
  }
}

main();

