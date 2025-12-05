import type { RawNhlGame, NhlTeamBoxscore } from '../types/RawNhlGame';
import type { PlayerGameStats } from '../../../frontend/hotmob/types/PlayerGameStats';
import { normalizePosition, type PlayerPosition } from '../util/normalizePosition';

/**
 * Partial PlayerGameStats from NHL API data.
 * Contains fields that NHL API can provide, including identity and individual stats.
 */
export type NhlPartial = Pick<PlayerGameStats, 'playerId' | 'name' | 'team' | 'position'> & {
  individual?: PlayerGameStats['individual'];
  icetime?: PlayerGameStats['icetime'];
  // Goalie-specific stats (when this partial represents a goalie)
  isGoalie?: boolean;
  nhlGoalie?: NhlGoaliePartial;
};

/**
 * Raw goalie stats shape from NHL API boxscore.
 * We only care about a subset of fields that are useful for the UI.
 */
type RawNhlGoalieStats = {
  timeOnIce?: string;
  shots?: number;
  saves?: number;
  savePercentage?: number;
  powerPlaySaves?: number;
  powerPlayShotsAgainst?: number;
  shortHandedSaves?: number;
  shortHandedShotsAgainst?: number;
  evenSaves?: number;
  evenShotsAgainst?: number;
  decision?: string;
  goalsAgainst?: number;
};

/**
 * Goalie-specific partial extracted from NHL API.
 * This is later merged into the full GoalieStats block in mergePlayerParts.
 */
export type NhlGoaliePartial = {
  isGoalie: true;
  saves: number;
  shotsAgainst: number;
  savePct: number | null;

  evShotsAgainst: number;
  evSaves: number;
  ppShotsAgainst: number;
  ppSaves: number;
  pkShotsAgainst: number;
  pkSaves: number;

  goalsAgainst: number;
  decision: string | null;
  toiSeconds: number;
};

/**
 * Helper to parse TOI string (e.g., "15:30" -> seconds)
 */
function parseToiToSeconds(toi: string | undefined): number {
  if (!toi) return 0;
  const [mins, secs] = toi.split(':').map(Number);
  return ((mins || 0) * 60) + (secs || 0);
}

/**
 * Maps NHL boxscore data to an array of partial PlayerGameStats.
 * Extracts player info (playerId, name, team, position) from both home and away teams.
 * 
 * @param raw - RawNhlGame from NHL API boxscore endpoint
 * @returns Array of NhlPartial objects containing player identity info
 */
export function mapNhlPlayersToPartials(raw: RawNhlGame): NhlPartial[] {
  const result: NhlPartial[] = [];

  // Get teams from either liveData.boxscore.teams or legacy teams structure
  const teams = raw.liveData?.boxscore?.teams ?? raw.teams;
  if (!teams) {
    console.warn('[mapNhlPlayersToPartials] No teams data found in NHL response');
    return result;
  }

  // Process home and away teams
  const sides: Array<['home' | 'away', NhlTeamBoxscore]> = [
    ['home', teams.home],
    ['away', teams.away],
  ];

  for (const [, teamBoxscore] of sides) {
    const teamCode =
      teamBoxscore.team.abbreviation ??
      teamBoxscore.team.abbrev ??
      teamBoxscore.team.name ??
      'UNK';

    const playersObj = teamBoxscore.players;
    if (!playersObj) continue;

    // Iterate over all players in the team
    for (const key of Object.keys(playersObj)) {
      const player = playersObj[key];
      const person = player.person;
      const position = player.position;

      if (!person) continue;

      const name = person.fullName || 'Unknown';
      const playerId = String(person.id);

      // Extract position code from NHL API response and normalize it
      // NHL API uses codes like: C, L, R, D, G
      // normalizePosition will convert L→LW, R→RW, etc.
      const posCode = position?.code || position?.abbreviation || 'F';
      const normalizedPos = normalizePosition(posCode);
      // NHL is source of truth, so use F as fallback if normalization fails (shouldn't happen)
      const mappedPos: PlayerPosition = normalizedPos ?? 'F';

      // Extract individual stats from player.stats
      const stats = player.stats;
      const skaterStats = stats?.skaterStats;
      const goalieStats = stats?.goalieStats as RawNhlGoalieStats | undefined;
      
      // Determine if this is a goalie (has goalie stats or position is G)
      const isGoalie = mappedPos === 'G' || (goalieStats && Object.keys(goalieStats).length > 0);
      
      // Extract individual stats (for skaters)
      const individual = !isGoalie && skaterStats ? {
        goals: skaterStats.goals ?? 0,
        assists: skaterStats.assists ?? 0,
        points: ((skaterStats.goals ?? 0) + (skaterStats.assists ?? 0)),
        shots: skaterStats.shots ?? 0,
        plusMinus: skaterStats.plusMinus,
        pim: skaterStats.penaltyMinutes,
        faceoffWins: skaterStats.faceoffWins ?? skaterStats.faceOffWins,
        faceoffLosses: skaterStats.faceOffTaken ? (skaterStats.faceOffTaken - (skaterStats.faceoffWins ?? skaterStats.faceOffWins ?? 0)) : undefined,
        blockedShots: skaterStats.blocked,
        hits: skaterStats.hits,
        takeaways: skaterStats.takeaways,
        giveaways: skaterStats.giveaways,
      } : undefined;
      
      // Extract TOI (for skaters, it's in skaterStats.timeOnIce; for goalies, it's in goalieStats.timeOnIce)
      const toiString = !isGoalie 
        ? skaterStats?.timeOnIce
        : goalieStats?.timeOnIce;
      const toiSeconds = parseToiToSeconds(toiString);

      // Build goalie partial if this is a goalie
      let nhlGoalie: NhlGoaliePartial | undefined;
      if (isGoalie && goalieStats) {
        const shotsAgainst = goalieStats.shots ?? 0;
        const saves = goalieStats.saves ?? 0;

        // Save percentage in the API can be either a fraction (0.9375)
        // or already a percentage (93.75). Normalize to 0–100 range.
        let savePct: number | null = null;
        if (goalieStats.savePercentage !== undefined) {
          const raw = goalieStats.savePercentage;
          savePct = raw > 1 ? raw : raw * 100;
        } else if (shotsAgainst > 0) {
          savePct = (saves / shotsAgainst) * 100;
        }

        nhlGoalie = {
          isGoalie: true,
          saves,
          shotsAgainst,
          savePct: savePct ?? null,
          evShotsAgainst: goalieStats.evenShotsAgainst ?? 0,
          evSaves: goalieStats.evenSaves ?? 0,
          ppShotsAgainst: goalieStats.powerPlayShotsAgainst ?? 0,
          ppSaves: goalieStats.powerPlaySaves ?? 0,
          pkShotsAgainst: goalieStats.shortHandedShotsAgainst ?? 0,
          pkSaves: goalieStats.shortHandedSaves ?? 0,
          goalsAgainst: goalieStats.goalsAgainst ?? 0,
          decision: goalieStats.decision ?? null,
          toiSeconds,
        };
      }

      const partial: NhlPartial = {
        playerId,
        name,
        team: teamCode,
        position: mappedPos,
        individual,
        icetime: toiSeconds > 0 ? {
          ev: 0, // NHL API doesn't provide breakdown, will be filled from NST
          pp: 0,
          pk: 0,
          total: toiSeconds / 60, // Convert seconds to minutes for consistency with NST
        } : undefined,
        isGoalie: isGoalie || undefined,
        nhlGoalie,
      };

      result.push(partial);
    }
  }

  return result;
}

/**
 * Legacy function for backwards compatibility.
 * Converts a raw NHL player record into a partial PlayerGameStats object.
 * @deprecated Use mapNhlPlayersToPartials instead
 */
export function mapNhlToPartialPlayer(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  player: any,
  gameId: string
): NhlPartial {
  const fullName = `${player.firstName || ''} ${player.lastName || ''}`.trim();
  const playerId = String(player.playerId || '');

  const posCode = (player.position || 'F').toUpperCase();
  let mappedPos: PlayerGameStats['position'] = 'F';

  if (posCode === 'C') mappedPos = 'C';
  else if (posCode === 'L' || posCode === 'LW') mappedPos = 'LW';
  else if (posCode === 'R' || posCode === 'RW') mappedPos = 'RW';
  else if (posCode === 'D' || posCode === 'DEF') mappedPos = 'D';
  else if (posCode === 'G') mappedPos = 'G';

  return {
    playerId,
    name: fullName || 'Unknown',
    team: player.teamAbbrev || 'UNK',
    position: mappedPos,
  };
}

