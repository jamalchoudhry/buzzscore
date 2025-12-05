import type { RawNstRow } from '../types/RawNstRow';
import { normalizePosition } from '../util/normalizePosition';

/**
 * Filters out junk rows from raw NST data.
 * 
 * Removes:
 * - Rows without player names
 * - Team summary rows (team names in player column)
 * - Rows with no meaningful stats (0 TOI, 0 events, 0 individual stats)
 * - Goalies (position 'G') - goalies are sourced from MoneyPuck/NHL instead of NST
 * 
 * @param rows - Array of raw NST rows to filter
 * @returns Filtered array of valid player rows (skaters only, no goalies)
 */
export function filterRawNstRows(rows: RawNstRow[]): RawNstRow[] {
  return rows.filter((r) => {
    // Must have a player name
    if (!r.playerName || !r.playerName.trim()) {
      return false;
    }

    // Filter out goalies - they are sourced from MoneyPuck/NHL, not NST
    const normalizedPos = normalizePosition(r.position);
    if (normalizedPos === 'G') {
      return false;
    }

    // Drop rows that are clearly not real players
    const nameLower = r.playerName.trim().toLowerCase();

    // Filter out obvious team-summary or junk rows
    const junkPatterns = [
      'islanders', 'kraken', 'team', 'player', 'sabres', 'hurricanes',
      'bruins', 'maple leafs', 'canadiens', 'senators', 'lightning',
      'panthers', 'red wings', 'blue jackets', 'rangers', 'devils',
      'flyers', 'penguins', 'capitals', 'blackhawks', 'avalanche',
      'stars', 'wild', 'predators', 'blues', 'jets', 'ducks', 'kings',
      'sharks', 'flames', 'oilers', 'canucks', 'golden knights',
      'coyotes', 'mammoth', 'final', 'forwards', 'defense', 'defence',
      '1 2 3 final', 'period', '1st', '2nd', '3rd'
    ];

    if (junkPatterns.includes(nameLower)) {
      return false;
    }

    // Check for meaningful stats
    const noOnIceEvents = r.cf === 0 && r.ca === 0;
    const noIndividual = r.goals === 0 && r.assists === 0 && r.shots === 0;

    // If TOI is 0 AND no events AND no individual stats → useless row
    if (r.toi === 0 && noOnIceEvents && noIndividual) {
      return false;
    }

    return true;
  });
}

