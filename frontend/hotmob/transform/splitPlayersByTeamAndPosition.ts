import type { PlayerGameStats } from '../types/PlayerGameStats';

export type TeamPositionBuckets = {
  forwards: PlayerGameStats[];
  defence: PlayerGameStats[];
  goalies: PlayerGameStats[];
};

/**
 * Normalizes team abbreviation for comparison (uppercase, trimmed)
 */
function normalizeTeam(team: string | null | undefined): string {
  return (team ?? '').trim().toUpperCase();
}

/**
 * Splits players by team and position into organized buckets.
 * 
 * @param players - Array of PlayerGameStats to split
 * @param teamCode - Team abbreviation to filter by (e.g., 'TOR', 'BOS')
 * @returns Object with forwards, defence, and goalies arrays for that team
 */
export function splitPlayersByTeamAndPosition(
  players: PlayerGameStats[],
  teamCode: string
): TeamPositionBuckets {
  const team = normalizeTeam(teamCode);

  // Filter players to only those on the specified team
  const teamPlayers = players.filter((p) => normalizeTeam(p.team) === team);

  // Separate by position
  const forwards = teamPlayers.filter((p) => {
    const pos = (p.position ?? '').toUpperCase();
    return ['C', 'LW', 'RW', 'F'].includes(pos);
  });

  const defence = teamPlayers.filter(
    (p) => (p.position ?? '').toUpperCase() === 'D'
  );

  const goalies = teamPlayers.filter(
    (p) => (p.position ?? '').toUpperCase() === 'G'
  );

  return {
    forwards,
    defence,
    goalies,
  };
}

