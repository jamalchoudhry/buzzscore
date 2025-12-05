import type { PlayerGameStats } from '../types/PlayerGameStats';

/**
 * Groups player stats by team abbreviation.
 * Returns an object with team abbreviations as keys and arrays of players as values.
 */
export function groupByTeam(
  players: PlayerGameStats[]
): { [team: string]: PlayerGameStats[] } {
  return players.reduce((acc, player) => {
    const team = player.team;
    if (!acc[team]) {
      acc[team] = [];
    }
    acc[team].push(player);
    return acc;
  }, {} as { [team: string]: PlayerGameStats[] });
}

