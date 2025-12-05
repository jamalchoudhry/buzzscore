import { useEffect, useState } from 'react';
import type { PlayerGameStats } from '../types/PlayerGameStats';
import type { GameMeta } from '../types/GameMeta';
import { getGameStats } from '../api/getGameStats';
import { getGameMeta } from '../api/getGameMeta';

type UseGameStatsResult = {
  stats: PlayerGameStats[] | null;
  meta: GameMeta | null;
  loading: boolean;
  error: string | null;
};

/**
 * React hook for fetching and managing game stats and metadata.
 * Handles loading states, errors, and automatic cleanup.
 */
export function useGameStats(gameId: string, season?: string): UseGameStatsResult {
  const [stats, setStats] = useState<PlayerGameStats[] | null>(null);
  const [meta, setMeta] = useState<GameMeta | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);

      try {
        // First get meta to extract season if needed
        const metaRes = await getGameMeta(gameId);
        if (cancelled) return;
        
        // Use provided season or extract from meta
        const effectiveSeason = season || metaRes?.season;
        
        const statsRes = await getGameStats(gameId, effectiveSeason);
        if (cancelled) return;

        setStats(statsRes);
        setMeta(metaRes);
      } catch (err: any) {
        if (cancelled) return;
        setError(err?.message ?? 'Failed to load game data');
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    if (gameId) {
      load();
    }

    return () => {
      cancelled = true;
    };
  }, [gameId, season]);

  return { stats, meta, loading, error };
}

