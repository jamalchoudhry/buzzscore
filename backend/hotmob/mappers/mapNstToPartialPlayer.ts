import type { RawNstRow, StrengthSituation } from '../types/RawNstRow';
import type { PlayerGameStats, OnIceStats } from '../../../frontend/hotmob/types/PlayerGameStats';
import { normalizePosition } from '../util/normalizePosition';

/**
 * Key used to group rows per player.
 * Format: "team::playername" (lowercase)
 */
export function makeNstPlayerKey(row: RawNstRow): string {
  return `${row.team}::${row.playerName}`.toLowerCase();
}

/**
 * Partial PlayerGameStats containing on-ice data from NST for a specific strength situation.
 * This represents a row with significant TOI and event activity.
 * Now includes the strength situation so we can aggregate by situation.
 */
export type NstOnIcePartial = Pick<
  PlayerGameStats,
  'playerId' | 'name' | 'team' | 'position' | 'icetime'
> & {
  situation: StrengthSituation;
  onIce: OnIceStats;
};

/**
 * Partial containing individual stats from NST.
 * This represents a row with low/no TOI but individual counting stats.
 */
export type NstIndividualPartial = {
  playerKey: string;
  individual: PlayerGameStats['individual'];
};

/**
 * Thresholds to distinguish on-ice vs individual rows.
 * 
 * Note: PP and PK situations may have lower event counts (fewer scoring chances),
 * so we use a lower threshold for those situations to ensure they're not filtered out.
 * Special teams also often have shorter TOI (30-90 seconds), so we use a lower TOI threshold.
 */
const MIN_ON_ICE_TOI_SECONDS = 60; // 1 minute (for ALL/EV5v5)
const MIN_ON_ICE_TOI_SECONDS_SPECIAL_TEAMS = 15; // 15 seconds (for PP/PK - much lower since shifts are short)
const MIN_ON_ICE_EVENTS = 5; // CF + CA above this => treat as on-ice (for ALL/EV5v5)
const MIN_ON_ICE_EVENTS_SPECIAL_TEAMS = 0; // For PP/PK, accept any event count if TOI is sufficient

/**
 * Converts a raw NST row into either an on-ice partial or an individual partial.
 * Uses TOI and event activity to determine the row type.
 * 
 * @returns Either an on-ice partial (with TOI and on-ice stats) or an individual partial (with counting stats only)
 */
export function mapNstRowToOnIceOrIndividual(
  row: RawNstRow
): 
  | { type: 'onIce'; playerKey: string; partial: NstOnIcePartial }
  | { type: 'individual'; playerKey: string; partial: NstIndividualPartial } {
  const playerKey = makeNstPlayerKey(row);
  const totalEvents = row.cf + row.ca;

  // Determine if this is an on-ice row or individual row
  // For PP/PK situations, use lower thresholds since they naturally have fewer events and shorter TOI
  const isSpecialTeams = row.situation === 'PP' || row.situation === 'PK';
  const toiThreshold = isSpecialTeams ? MIN_ON_ICE_TOI_SECONDS_SPECIAL_TEAMS : MIN_ON_ICE_TOI_SECONDS;
  const eventThreshold = isSpecialTeams ? MIN_ON_ICE_EVENTS_SPECIAL_TEAMS : MIN_ON_ICE_EVENTS;
  
  const isOnIce =
    row.toi >= toiThreshold && totalEvents >= eventThreshold;

  if (isOnIce) {
    // Convert TOI from seconds to minutes
    const toiMinutes = row.toi / 60;

    // Validate position - only use if normalized successfully, otherwise default to 'F'
    const normalizedPos = normalizePosition(row.position);
    const position: PlayerGameStats['position'] = normalizedPos ?? 'F';

    // Extract TOI by situation for icetime breakdown
    // For now, we'll use the situation to determine which icetime field to populate
    // TODO: If NST provides separate TOI columns per situation, use those
    let ev = 0, pp = 0, pk = 0;
    
    // Map situation to icetime fields
    if (row.situation === 'EV5v5') {
      ev = toiMinutes;
    } else if (row.situation === 'PP') {
      pp = toiMinutes;
    } else if (row.situation === 'PK') {
      pk = toiMinutes;
    } else {
      // ALL situation - we'll need to aggregate from other situations
      // For now, assume it's mostly EV
      ev = toiMinutes;
    }

    const partial: NstOnIcePartial = {
      playerId: playerKey, // TODO: Replace with proper ID mapping system later
      name: row.playerName,
      team: row.team,
      position,
      situation: row.situation,
      icetime: {
        ev,
        pp,
        pk,
        total: toiMinutes, // This will be aggregated across all situations later
      },
      onIce: {
        cf: row.cf,
        ca: row.ca,
        cfPercent: row.cfPercent,
        xgf: row.xgf,
        xga: row.xga,
        xgfPercent: row.xgfPercent,
        ff: row.ff,
        fa: row.fa,
        ffPercent: row.ffPercent,
        sf: row.sf,
        sa: row.sa,
        sfPercent: row.sfPercent,
        gf: row.gf,
        ga: row.ga,
        gfPercent: row.gfPercent,
        scf: row.scf,
        sca: row.sca,
        scfPercent: row.scfPercent,
        hdcf: row.hdcf,
        hdca: row.hdca,
        hdcfPercent: row.hdcfPercent,
        pdo: row.pdo,
        // Individual xG per situation (from NST individual stats tables)
        ixg: row.ixg,
      },
    };

    return { type: 'onIce', playerKey, partial };
  }

  // Otherwise, treat as individual stats
  const indivPartial: NstIndividualPartial = {
    playerKey,
    individual: {
      goals: row.goals,
      assists: row.assists,
      points: row.goals + row.assists,
      shots: row.shots,
      // Include ixG if available (from NST individual stats tables)
      ixg: row.ixg,
    },
  };

  return { type: 'individual', playerKey, partial: indivPartial };
}

