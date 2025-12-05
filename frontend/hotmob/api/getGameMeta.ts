import type { GameMeta } from '../types/GameMeta';

/**
 * Fetches game metadata from the backend ingestion layer.
 * The API route will handle on-demand ingestion if JSON files don't exist.
 * No longer falls back to legacy API - ingestion is the single source of truth.
 */
export async function getGameMeta(gameId: string): Promise<GameMeta | null> {
  try {
    const response = await fetch(`/api/games/${gameId}/meta`);
    
    if (!response.ok) {
      const errorText = await response.text();
      console.error(`[BuzzScore] API route returned ${response.status} for game ${gameId}:`, errorText);
      return null;
    }
    
    const meta: GameMeta = await response.json();
    return meta;
  } catch (error) {
    console.error(`[BuzzScore] Error loading game meta for ${gameId}:`, error);
    return null;
  }
}

