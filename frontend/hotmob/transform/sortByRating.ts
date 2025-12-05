import type { PlayerGameStats } from '../types/PlayerGameStats';
import type { RatedPlayerGameStats } from '../ratings/attach/attachRatings';

/**
 * Gets the rating value from a player (supports both PlayerGameStats and RatedPlayerGameStats).
 */
function getRating(player: PlayerGameStats | RatedPlayerGameStats): number {
  const ratedPlayer = player as RatedPlayerGameStats;
  if ('ratings' in ratedPlayer && ratedPlayer.ratings) {
    return ratedPlayer.ratings.overall * 10; // Scale 0-1 to 0-10
  }
  return player.rating;
}

/**
 * Sorts players by rating in descending order (highest rated first).
 * Returns a new array without mutating the input.
 * Supports both PlayerGameStats and RatedPlayerGameStats.
 */
export function sortByRating(players: (PlayerGameStats | RatedPlayerGameStats)[]): (PlayerGameStats | RatedPlayerGameStats)[] {
  return [...players].sort((a, b) => getRating(b) - getRating(a));
}

