import { NextRequest, NextResponse } from 'next/server';
import fs from 'node:fs/promises';
import path from 'node:path';
import type { GameMeta } from '@/hotmob/types/GameMeta';
// @ts-ignore - backend code outside frontend tsconfig
import { ingestGame } from '../../../../../../backend/hotmob/jobs/ingestGame';

/**
 * Helper to get the meta JSON file path.
 * Data files are in the workspace root: data/games/{gameId}.meta.json
 */
function metaPath(gameId: string): string {
  // process.cwd() is frontend/ when running Next.js, so go up one level to workspace root
  return path.join(process.cwd(), '..', 'data', 'games', `${gameId}.meta.json`);
}

/**
 * API route to serve game metadata from JSON files.
 * If JSON doesn't exist, triggers on-demand ingestion via ingestGame().
 */
export async function GET(
  request: NextRequest,
  { params }: { params: { gameId: string } }
) {
  const { gameId } = params;
  const filePath = metaPath(gameId);

  try {
    // Try to read existing JSON file first (fast path)
    const raw = await fs.readFile(filePath, 'utf8');
    const meta = JSON.parse(raw) as GameMeta;
    
    console.log(`[MetaRoute] Loaded meta from JSON for game ${gameId}`);
    
    return NextResponse.json(meta);
  } catch (err: any) {
    if (err?.code !== 'ENOENT') {
      // Unexpected file system error
      console.error('[MetaRoute] FS error reading meta JSON for', gameId, err);
      return NextResponse.json(
        { error: 'Internal server error' },
        { status: 500 }
      );
    }

    // File missing: ingest on-demand
    try {
      console.log(`[MetaRoute] No JSON for ${gameId}, ingesting on-demand...`);
      const merged = await ingestGame(gameId);
      // ingestGame already saves JSON; we just respond with the in-memory result
      console.log(`[MetaRoute] ✅ Ingested game ${gameId}, meta:`, merged.meta);
      
      return NextResponse.json(merged.meta);
    } catch (ingestErr: any) {
      console.error('[MetaRoute] ❌ Ingest failed for', gameId, ':', ingestErr?.message ?? ingestErr);
      return NextResponse.json(
        { error: 'Failed to ingest game', details: ingestErr?.message },
        { status: 500 }
      );
    }
  }
}

