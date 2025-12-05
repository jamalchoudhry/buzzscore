import type { GameEvent, StrengthState, EventKind, ScoreState } from '../types/GameEvent';

/**
 * Fetch normalized play-by-play events for a game from the NHL Web API.
 *
 * Uses the official endpoint:
 *   https://api-web.nhle.com/v1/gamecenter/{gameId}/play-by-play
 *
 * This mirrors the Python-side extraction logic but returns a normalized
 * GameEvent[] that can be used for per-player summaries and (optionally)
 * the Event Map UI.
 */
export async function fetchGameEvents(gameId: string): Promise<GameEvent[]> {
  const trimmedId = String(gameId).trim();
  if (!trimmedId) {
    console.warn('[fetchGameEvents] Empty gameId provided');
    return [];
  }

  const url = `https://api-web.nhle.com/v1/gamecenter/${trimmedId}/play-by-play`;

  try {
    const res = await fetch(url, {
      headers: {
        Accept: 'application/json',
      },
    });

    if (!res.ok) {
      console.warn(
        `[fetchGameEvents] NHL play-by-play error for gameId=${gameId}: ${res.status} ${res.statusText}`
      );
      return [];
    }

    const json = await res.json();
    return mapPbpToGameEvents(json);
  } catch (err: any) {
    console.error(
      `[fetchGameEvents] Failed to fetch play-by-play for gameId=${gameId}: ${err?.message || err}`
    );
    return [];
  }
}

function mapPbpToGameEvents(pbp: any): GameEvent[] {
  if (!pbp || typeof pbp !== 'object') return [];

  const gameId: number = typeof pbp.id === 'number' ? pbp.id : Number(pbp.id) || 0;

  const homeTeam = pbp.homeTeam || {};
  const awayTeam = pbp.awayTeam || {};
  const homeAbbrev: string = homeTeam.abbrev || homeTeam.abbreviation || 'HOME';
  const awayAbbrev: string = awayTeam.abbrev || awayTeam.abbreviation || 'AWAY';
  const homeId: number | null =
    typeof homeTeam.id === 'number' ? homeTeam.id : homeTeam.id ? Number(homeTeam.id) : null;
  const awayId: number | null =
    typeof awayTeam.id === 'number' ? awayTeam.id : awayTeam.id ? Number(awayTeam.id) : null;

  // Roster lookup for player names (used for legacy fields / tooltips)
  const rosterSpots: any[] = Array.isArray(pbp.rosterSpots) ? pbp.rosterSpots : [];
  const rosterNames = new Map<number, string>();
  for (const spot of rosterSpots) {
    const playerId = typeof spot.playerId === 'number' ? spot.playerId : Number(spot.playerId);
    if (!playerId) continue;
    const firstName =
      typeof spot.firstName === 'string'
        ? spot.firstName
        : spot.firstName?.default ?? '';
    const lastName =
      typeof spot.lastName === 'string'
        ? spot.lastName
        : spot.lastName?.default ?? '';
    const fullName = `${firstName || ''} ${lastName || ''}`.trim();
    if (fullName) {
      rosterNames.set(playerId, fullName);
    }
  }

  const plays: any[] = Array.isArray(pbp.plays) ? pbp.plays : [];
  const events: GameEvent[] = [];

  for (const play of plays) {
    const details = play.details;
    if (!details || typeof details !== 'object') continue;

    const xCoord = details.xCoord;
    const yCoord = details.yCoord;
    if (xCoord === null || xCoord === undefined || yCoord === null || yCoord === undefined) {
      continue; // Only include events with coordinates we can plot
    }

    const rawType = String(play.typeDescKey || '').toLowerCase();
    const kind = mapEventKind(rawType);
    if (!kind) continue; // Skip uninteresting event types

    const periodDesc = play.periodDescriptor || {};
    const period: number =
      typeof periodDesc.number === 'number'
        ? periodDesc.number
        : Number(periodDesc.number) || 0;

    const timeInPeriod: string =
      typeof play.timeInPeriod === 'string'
        ? play.timeInPeriod
        : (play.timeRemaining as string) || '';

    const secondsElapsed = computeSecondsElapsed(period, timeInPeriod);

    // Determine event team
    let teamAbbrev = '';
    const owner = details.eventOwnerTeamId;
    if (owner && typeof owner === 'object') {
      teamAbbrev = owner.abbrev || owner.abbreviation || '';
    } else if (owner !== null && owner !== undefined) {
      const ownerId = typeof owner === 'number' ? owner : Number(owner);
      if (homeId !== null && ownerId === homeId) {
        teamAbbrev = homeAbbrev;
      } else if (awayId !== null && ownerId === awayId) {
        teamAbbrev = awayAbbrev;
      }
    }

    if (!teamAbbrev) {
      // If we can't resolve a team, skip the event (should be rare)
      continue;
    }

    const opponentAbbrev = teamAbbrev === homeAbbrev ? awayAbbrev : homeAbbrev;

    // Strength from situationCode (e.g. "5v5", "5v4", "4v5")
    const situationCode: string = String(
      play.situationCode || details.situationCode || ''
    );
    const strength = deriveStrength(
      situationCode,
      teamAbbrev,
      homeAbbrev,
      awayAbbrev
    );

    // Score state at time of event (if available)
    const homeScore: number =
      typeof play.homeScore === 'number' ? play.homeScore : Number(play.homeScore) || 0;
    const awayScore: number =
      typeof play.awayScore === 'number' ? play.awayScore : Number(play.awayScore) || 0;

    let teamScore = 0;
    let oppScore = 0;
    if (teamAbbrev === homeAbbrev) {
      teamScore = homeScore;
      oppScore = awayScore;
    } else if (teamAbbrev === awayAbbrev) {
      teamScore = awayScore;
      oppScore = homeScore;
    }

    const scoreState: ScoreState =
      teamScore > oppScore ? 'LEADING' : teamScore < oppScore ? 'TRAILING' : 'TIED';

    // Primary / secondary player IDs
    let primaryPlayerId: number | undefined;
    let secondaryPlayerId: number | undefined;

    if (typeof details.scoringPlayerId === 'number') {
      primaryPlayerId = details.scoringPlayerId;
    } else if (details.playerId !== undefined) {
      primaryPlayerId =
        typeof details.playerId === 'number' ? details.playerId : Number(details.playerId);
    }

    // Try to derive a secondary player from typical assist / victim / drawn-by fields
    const candidateSecondaryFields = [
      'assist1PlayerId',
      'assist2PlayerId',
      'hitteePlayerId',
      'penaltyOnPlayerId',
      'drawnByPlayerId',
    ];
    for (const key of candidateSecondaryFields) {
      const value = (details as any)[key];
      if (value !== undefined && value !== null) {
        const parsed =
          typeof value === 'number'
            ? value
            : Number(value);
        if (parsed && parsed !== primaryPlayerId) {
          secondaryPlayerId = parsed;
          break;
        }
      }
    }

    const playerName =
      primaryPlayerId && rosterNames.has(primaryPlayerId)
        ? rosterNames.get(primaryPlayerId)
        : '';

    const descriptionParts: string[] = [];
    if (playerName) descriptionParts.push(playerName);
    descriptionParts.push(rawType.replace(/-/g, ' '));
    const description = descriptionParts.join(' - ');

    const event: GameEvent = {
      gameId,
      eventId: play.eventId ?? `${period}-${timeInPeriod}-${rawType}`,
      period,
      periodTime: timeInPeriod,
      secondsElapsed,
      strength,
      scoreState,
      teamAbbrev,
      opponentAbbrev,
      primaryPlayerId,
      secondaryPlayerId,
      xCoord: typeof xCoord === 'number' ? xCoord : Number(xCoord) || 0,
      yCoord: typeof yCoord === 'number' ? yCoord : Number(yCoord) || 0,
      kind,
      shotDanger: null,
      // Legacy / UI fields
      type: rawType,
      typeDescKey: play.typeDescKey || '',
      timeInPeriod,
      timeRemaining: play.timeRemaining || '',
      zoneCode: details.zoneCode || '',
      team: teamAbbrev,
      playerName: playerName || undefined,
      playerId: primaryPlayerId,
      description,
    };

    events.push(event);
  }

  return events;
}

function computeSecondsElapsed(period: number, timeInPeriod: string): number {
  const [mmStr, ssStr] = (timeInPeriod || '0:00').split(':');
  const mm = Number(mmStr) || 0;
  const ss = Number(ssStr) || 0;
  const periodSeconds = mm * 60 + ss;
  // Each regulation period is 20 minutes; OT is treated the same for now.
  return (Math.max(period - 1, 0) * 20 * 60) + periodSeconds;
}

function deriveStrength(
  situationCode: string,
  teamAbbrev: string,
  homeAbbrev: string,
  awayAbbrev: string
): StrengthState {
  if (!situationCode) return 'Other';

  const match = situationCode.match(/^(\d)v(\d)/);
  if (!match) return 'Other';

  const homeSkaters = Number(match[1]) || 5;
  const awaySkaters = Number(match[2]) || 5;

  let forSkaters = 5;
  let againstSkaters = 5;

  if (teamAbbrev === homeAbbrev) {
    forSkaters = homeSkaters;
    againstSkaters = awaySkaters;
  } else if (teamAbbrev === awayAbbrev) {
    forSkaters = awaySkaters;
    againstSkaters = homeSkaters;
  }

  if (forSkaters === 5 && againstSkaters === 5) {
    return 'EV5v5';
  }

  if (forSkaters === 4 && againstSkaters === 4) {
    return 'EV4v4';
  }

  if (forSkaters === 3 && againstSkaters === 3) {
    return 'EV3v3';
  }

  if (forSkaters > againstSkaters) {
    // Simplify any advantage state to PP for now (5v4, 5v3, 4v3, etc.)
    return 'PP';
  }

  if (forSkaters < againstSkaters) {
    // Any disadvantage state treated as PK (4v5, 3v5, etc.)
    return 'PK';
  }

  return 'Other';
}

function mapEventKind(rawType: string): EventKind | null {
  switch (rawType) {
    case 'goal':
      return 'GOAL';
    case 'shot-on-goal':
    case 'shot':
      return 'SHOT_ON_GOAL';
    case 'missed-shot':
      return 'MISSED_SHOT';
    case 'blocked-shot':
      return 'BLOCKED_SHOT';
    case 'hit':
      return 'HIT';
    case 'takeaway':
      return 'TAKEAWAY';
    case 'giveaway':
      return 'GIVEAWAY';
    case 'penalty':
      return 'PENALTY';
    default:
      return null;
  }
}


