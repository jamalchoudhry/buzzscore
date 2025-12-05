import type { PlayerGameStats } from '../../../frontend/hotmob/types/PlayerGameStats';

export type FilterMergedPlayersOptions = {
  maxPerTeam?: number; // max players per team (e.g. 20)
  maxGoaliesPerTeam?: number; // e.g. 2
  minTotalToiSeconds?: number; // drop pure scratches, e.g. 1 second
  homeTeam?: string; // home team abbreviation (for filtering)
  awayTeam?: string; // away team abbreviation (for filtering)
};

const DEFAULT_OPTIONS: FilterMergedPlayersOptions = {
  maxPerTeam: 20, // 18 skaters + up to 2 goalies-ish
  maxGoaliesPerTeam: 2,
  minTotalToiSeconds: 1,
};

/**
 * Normalizes team abbreviation for comparison (uppercase, trimmed)
 */
function normalizeTeam(team: string | undefined | null): string {
  return (team ?? '').trim().toUpperCase();
}

/**
 * Filters merged players to select a tracked roster per game.
 * 
 * Filters out:
 * - Players with TOI below threshold (pure scratches)
 * - Players not on home/away teams (if homeTeam/awayTeam provided)
 * - Excess players per team (beyond maxPerTeam)
 * - Excess goalies per team (beyond maxGoaliesPerTeam)
 * 
 * Selection logic:
 * - Keeps only players on home/away teams (if provided)
 * - Keeps top goalies by TOI (up to maxGoaliesPerTeam per team)
 * - Fills remaining slots with top skaters by TOI (up to maxPerTeam total per team)
 * 
 * @param players - Array of merged PlayerGameStats to filter
 * @param options - Filter options (defaults applied if not provided)
 * @returns Filtered array of PlayerGameStats
 */
export function filterMergedPlayers(
  players: PlayerGameStats[],
  options: FilterMergedPlayersOptions = DEFAULT_OPTIONS
): PlayerGameStats[] {
  const { 
    maxPerTeam, 
    maxGoaliesPerTeam, 
    minTotalToiSeconds,
    homeTeam,
    awayTeam,
  } = {
    ...DEFAULT_OPTIONS,
    ...options,
  };

  // Normalize team abbreviations for comparison
  const normHome = normalizeTeam(homeTeam);
  const normAway = normalizeTeam(awayTeam);

  // Step 1: Filter by valid TOI and by known team if provided
  const filtered = players.filter((p) => {
    const toi = p.icetime?.total ?? 0;
    if (toi < (minTotalToiSeconds ?? 1)) {
      return false;
    }

    const team = normalizeTeam(p.team);

    // If we know home/away teams, enforce that players must be on one of them
    // BUT: If player has no team info (UNK or empty), allow through to avoid filtering out
    // all players when team data isn't available from NST CSV
    const hasNoTeamInfo = !team || team === 'UNK' || team === '';
    const isPlaceholderTeams = (normHome === 'HOME' || normHome === 'AWAY') && 
                                (normAway === 'HOME' || normAway === 'AWAY');
    
    if (normHome || normAway) {
      // If player has no team info, allow through (they'll be in UNK bucket and can be split later)
      if (hasNoTeamInfo) {
        return true;
      }
      
      // If we have real team codes (not placeholders), enforce matching
      if (!isPlaceholderTeams) {
        if (team !== normHome && team !== normAway) {
          return false;
        }
      }
      // If teams are placeholders, allow players through even if they don't match
      // (they'll be grouped by whatever team they have, including 'UNK')
    }

    return true;
  });

  // Step 2: Group by team
  const byTeam = new Map<string, PlayerGameStats[]>();

  for (const p of filtered) {
    const team = normalizeTeam(p.team) || 'UNK';
    const list = byTeam.get(team) ?? [];
    list.push(p);
    byTeam.set(team, list);
  }

  const result: PlayerGameStats[] = [];

  for (const [team, teamPlayers] of byTeam.entries()) {
    // Separate goalies vs skaters by position
    const goalies = teamPlayers.filter(
      (p) => p.position.toUpperCase() === 'G'
    );
    const skaters = teamPlayers.filter(
      (p) => p.position.toUpperCase() !== 'G'
    );

    // Sort both groups by TOI descending
    goalies.sort((a, b) => b.icetime.total - a.icetime.total);
    skaters.sort((a, b) => b.icetime.total - a.icetime.total);

    // Limit goalies
    const limitedGoalies =
      maxGoaliesPerTeam !== undefined
        ? goalies.slice(0, maxGoaliesPerTeam)
        : goalies;

    // Calculate remaining slots for skaters
    let remainingSlots =
      maxPerTeam !== undefined ? maxPerTeam - limitedGoalies.length : undefined;

    // Limit skaters to remaining slots
    const limitedSkaters =
      remainingSlots !== undefined
        ? skaters.slice(0, Math.max(remainingSlots, 0))
        : skaters;

    result.push(...limitedGoalies, ...limitedSkaters);
  }

  return result;
}

