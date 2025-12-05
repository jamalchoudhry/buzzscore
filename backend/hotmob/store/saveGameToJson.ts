import fs from 'fs/promises';
import path from 'path';
import type { MergedGame } from '../types/MergedGame';

/**
 * Saves merged game data to JSON files.
 * Creates separate files for stats and metadata under data/games/.
 */
export async function saveGameToJson(gameId: string, merged: MergedGame): Promise<void> {
  const dir = path.join(process.cwd(), 'data', 'games');
  
  // Ensure directory exists
  await fs.mkdir(dir, { recursive: true });

  // Save stats array
  const statsPath = path.join(dir, `${gameId}.stats.json`);
  await fs.writeFile(
    statsPath,
    JSON.stringify(merged.stats, null, 2),
    'utf8'
  );

  // Save metadata
  const metaPath = path.join(dir, `${gameId}.meta.json`);
  await fs.writeFile(
    metaPath,
    JSON.stringify(merged.meta, null, 2),
    'utf8'
  );

  console.log(`[Store] Saved game ${gameId} to ${dir}`);
}

