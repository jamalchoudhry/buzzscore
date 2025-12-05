import type { PlayerGameStats } from '../../../frontend/hotmob/types/PlayerGameStats';
import type { GameMeta } from '../../../frontend/hotmob/types/GameMeta';

/**
 * Complete merged game data structure.
 * This is what gets saved to JSON and served to the frontend.
 */
export type MergedGame = {
  meta: GameMeta;
  stats: PlayerGameStats[];
};

