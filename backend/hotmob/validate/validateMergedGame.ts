import type { MergedGame } from '../types/MergedGame';

/**
 * Validates a merged game object to ensure data quality before saving.
 * Returns an array of error messages (empty if valid).
 */
export function validateMergedGame(game: MergedGame): string[] {
  const errors: string[] = [];

  // Validate metadata
  if (!game.meta.gameId) {
    errors.push('Missing gameId in GameMeta');
  }
  if (!game.meta.homeTeam || !game.meta.awayTeam) {
    errors.push('Missing homeTeam/awayTeam in GameMeta');
  }

  // Validate player stats
  for (const p of game.stats) {
    if (!p.playerId) {
      errors.push(`Player with empty playerId (name=${p.name})`);
    }
    if (!p.name || p.name.trim() === '') {
      errors.push(`Player with empty name (id=${p.playerId})`);
    }
    if (!p.team || p.team.trim() === '') {
      errors.push(`Player with empty team (name=${p.name})`);
    }

    // Validate TOI
    if (p.icetime.total < 0) {
      errors.push(`Negative TOI for ${p.name} (${p.icetime.total})`);
    }

    // Validate on-ice stats (required fields should not be NaN) for skaters only.
    // Goalies do not have on-ice CF/xGF stats.
    if (p.position !== 'G' && p.onIce) {
      if (
        Number.isNaN(p.onIce.cf) ||
        Number.isNaN(p.onIce.ca) ||
        Number.isNaN(p.onIce.xgf) ||
        Number.isNaN(p.onIce.xga)
      ) {
        errors.push(
          `NaN on-ice stats for ${p.name} (CF=${p.onIce.cf}, CA=${p.onIce.ca}, xGF=${p.onIce.xgf}, xGA=${p.onIce.xga})`
        );
      }
    }

    // Validate individual stats
    if (
      Number.isNaN(p.individual.goals) ||
      Number.isNaN(p.individual.assists) ||
      Number.isNaN(p.individual.points) ||
      Number.isNaN(p.individual.shots)
    ) {
      errors.push(`NaN individual stats for ${p.name}`);
    }

    // Warn about suspicious values (but don't error)
    if (p.icetime.total > 60) {
      // More than 60 minutes is suspicious (but possible in OT games)
      console.warn(`[validateMergedGame] Suspicious TOI for ${p.name}: ${p.icetime.total} minutes`);
    }
  }

  return errors;
}

