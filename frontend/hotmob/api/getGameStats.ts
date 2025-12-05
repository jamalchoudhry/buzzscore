import type { PlayerGameStats } from '../types/PlayerGameStats';

/**
 * Fetches game player stats from the backend ingestion layer.
 * The API route will handle on-demand ingestion if JSON files don't exist.
 * No longer falls back to legacy API - ingestion is the single source of truth.
 */
export async function getGameStats(gameId: string, season?: string): Promise<PlayerGameStats[]> {
  try {
    const response = await fetch(`/api/games/${gameId}/stats`);
    
    if (!response.ok) {
      const errorText = await response.text();
      console.error(`[BuzzScore] API route returned ${response.status} for game ${gameId}:`, errorText);
      throw new Error(`Failed to load game stats: ${response.status} ${errorText}`);
    }
    
    const stats: PlayerGameStats[] = await response.json();
    return stats;
  } catch (error) {
    console.error(`[BuzzScore] Error loading game stats for ${gameId}:`, error);
    throw error;
  }
}

