import type { GameMeta } from '../../../frontend/hotmob/types/GameMeta';
import type { RawNhlGame } from '../types/RawNhlGame';
import { normalizeTeam } from '../util/normalizeTeam';

/**
 * Merges game metadata from NHL API into a GameMeta object.
 * Supports both new (statsapi.web.nhl.com) and legacy API response formats.
 */
export function mergeGameMeta(gameId: string, nhl: RawNhlGame | null): GameMeta {
  if (!nhl) {
    // Return minimal metadata if NHL data is unavailable
    return {
      gameId,
      date: '',
      status: 'UNKNOWN',
      homeTeam: 'HOME',
      awayTeam: 'AWAY',
      homeScore: undefined,
      awayScore: undefined,
    };
  }

  // Try new API format first (liveData.boxscore.teams)
  const teams = nhl.liveData?.boxscore?.teams ?? nhl.teams;
  const linescore = nhl.liveData?.linescore;

  let homeTeam = 'HOME';
  let awayTeam = 'AWAY';
  let homeScore: number | undefined;
  let awayScore: number | undefined;

  if (teams) {
    const homeTeamRaw =
      teams.home.team.abbreviation ??
      teams.home.team.abbrev ??
      teams.home.team.name ??
      'HOME';
    const awayTeamRaw =
      teams.away.team.abbreviation ??
      teams.away.team.abbrev ??
      teams.away.team.name ??
      'AWAY';
    
    // Normalize team codes to ensure they're valid 3-letter abbrevs
    homeTeam = normalizeTeam(homeTeamRaw) ?? homeTeamRaw.toUpperCase();
    awayTeam = normalizeTeam(awayTeamRaw) ?? awayTeamRaw.toUpperCase();

    // Get scores from linescore if available
    if (linescore) {
      homeScore = linescore.teams?.home?.goals;
      awayScore = linescore.teams?.away?.goals;
    } else if (teams.home.teamStats?.teamSkaterStats?.goals !== undefined) {
      homeScore = teams.home.teamStats.teamSkaterStats.goals;
      awayScore = teams.away.teamStats?.teamSkaterStats?.goals;
    }
  } else {
    // Fallback to legacy format
    const homeTeamRaw = nhl.homeTeam?.abbrev ?? nhl.homeTeam?.name ?? 'HOME';
    const awayTeamRaw = nhl.awayTeam?.abbrev ?? nhl.awayTeam?.name ?? 'AWAY';
    homeTeam = normalizeTeam(homeTeamRaw) ?? homeTeamRaw.toUpperCase();
    awayTeam = normalizeTeam(awayTeamRaw) ?? awayTeamRaw.toUpperCase();
    homeScore = nhl.homeTeam?.score;
    awayScore = nhl.awayTeam?.score;
  }

  // Get status
  const status =
    nhl.gameData?.status?.detailedState ??
    nhl.gameData?.status?.abstractGameState ??
    nhl.gameState ??
    'UNKNOWN';

  // Get date
  const date =
    nhl.gameData?.datetime?.dateTime ??
    nhl.gameData?.datetime?.officialDate ??
    nhl.gameDate ??
    '';

  return {
    gameId,
    date,
    status,
    homeTeam,
    awayTeam,
    homeScore,
    awayScore,
    isLive:
      status === 'LIVE' ||
      status === 'IN PROGRESS' ||
      status === 'IN PROGRESS - CRITICAL',
    period: linescore?.currentPeriod ?? nhl.period,
    periodType: linescore?.currentPeriodType ?? nhl.periodType,
    timeRemaining: linescore?.currentPeriodTimeRemaining ?? nhl.timeRemaining,
  };
}

