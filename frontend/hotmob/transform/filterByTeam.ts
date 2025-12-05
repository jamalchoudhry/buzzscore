import type { PlayerGameStats } from '../types/PlayerGameStats';
import type { RatedPlayerGameStats } from '../ratings/attach/attachRatings';

/**
 * Filters players by team abbreviation.
 * Returns a new array containing only players from the specified team.
 * Supports both PlayerGameStats and RatedPlayerGameStats.
 */
export function filterByTeam(
  players: (PlayerGameStats | RatedPlayerGameStats)[],
  team: string
): (PlayerGameStats | RatedPlayerGameStats)[] {
  return players.filter(player => player.team === team);
}

