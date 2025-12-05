import { NextRequest, NextResponse } from 'next/server';
import fs from 'node:fs/promises';
import path from 'node:path';
import type { PlayerGameStats } from '@/hotmob/types/PlayerGameStats';
// @ts-ignore - backend code outside frontend tsconfig
import { ingestGame } from '../../../../../../backend/hotmob/jobs/ingestGame';

/**
 * Helper to get the stats JSON file path.
 * Data files are in the workspace root: data/games/{gameId}.stats.json
 */
function statsPath(gameId: string): string {
  // process.cwd() is frontend/ when running Next.js, so go up one level to workspace root
  return path.join(process.cwd(), '..', 'data', 'games', `${gameId}.stats.json`);
}

/**
 * API route to serve game stats from JSON files.
 * If JSON doesn't exist, triggers on-demand ingestion via ingestGame().
 */
export async function GET(
  request: NextRequest,
  { params }: { params: { gameId: string } }
) {
  const { gameId } = params;
  const filePath = statsPath(gameId);

  try {
    // Try to read existing JSON file first (fast path)
    const raw = await fs.readFile(filePath, 'utf8');
    const stats = JSON.parse(raw) as PlayerGameStats[];
    
    console.log(`[StatsRoute] Loaded stats from JSON for game ${gameId} (${stats.length} players)`);
    
    return NextResponse.json(stats);
  } catch (err: any) {
    if (err?.code !== 'ENOENT') {
      // Unexpected file system error
      console.error('[StatsRoute] FS error reading stats JSON for', gameId, err);
      return NextResponse.json(
        { error: 'Internal server error' },
        { status: 500 }
      );
    }

    // File missing: ingest on-demand
    try {
      console.log(`[StatsRoute] No JSON for ${gameId}, ingesting on-demand...`);
      const merged = await ingestGame(gameId);
      // ingestGame already saves JSON; we just respond with the in-memory result
      console.log(`[StatsRoute] ✅ Ingested game ${gameId} (${merged.stats.length} players)`);
      
      return NextResponse.json(merged.stats);
    } catch (ingestErr: any) {
      console.error('[StatsRoute] ❌ Ingest failed for', gameId, ':', ingestErr?.message ?? ingestErr);
      return NextResponse.json(
        { error: 'Failed to ingest game', details: ingestErr?.message },
        { status: 500 }
      );
    }
  }
}

