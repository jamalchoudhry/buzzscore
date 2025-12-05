import type { PlayerGameStats } from '../types/PlayerGameStats';
import type { PlayerRating } from '@/types';
import type { RatedPlayerGameStats } from '../ratings/attach/attachRatings';

/**
 * Converts PlayerGameStats or RatedPlayerGameStats to PlayerRating format for backward compatibility.
 * This allows existing components to work with the new core types.
 * Prefer the single-game rating computed in the backend (player.rating).
 * If that is missing (older data), fall back to any attached category ratings (overall 0–1 → 0–10).
 */
export function toPlayerRating(player: PlayerGameStats | RatedPlayerGameStats): PlayerRating {
  // Prefer backend single-game rating if present
  const backendRating =
    typeof player.rating === 'number' && !Number.isNaN(player.rating)
      ? player.rating
      : null;

  // Fallback: older flow with attached category ratings (overall in 0–1 scale)
  const hasAttachedRatings =
    'ratings' in player && (player as RatedPlayerGameStats).ratings !== undefined;
  const attachedOverall = hasAttachedRatings
    ? (player as RatedPlayerGameStats).ratings.overall * 10
    : null;

  const rating = backendRating ?? attachedOverall ?? 0;

  // Normalize position values from various data sources
  // NHL uses "65" for goalies, "L" for left wing, "R" for right wing
  const positionStr = String(player.position);
  let normalizedPosition: 'C' | 'LW' | 'RW' | 'F' | 'D' | 'G';
  
  if (positionStr === '65' || positionStr === 'G') {
    normalizedPosition = 'G';
  } else if (positionStr === 'L' || positionStr === 'LW') {
    normalizedPosition = 'LW';
  } else if (positionStr === 'R' || positionStr === 'RW') {
    normalizedPosition = 'RW';
  } else if (['C', 'F', 'D'].includes(positionStr)) {
    normalizedPosition = positionStr as 'C' | 'F' | 'D';
  } else {
    // Fallback to original position if it's already valid, otherwise default to 'F'
    normalizedPosition = (['C', 'LW', 'RW', 'F', 'D', 'G'].includes(player.position) 
      ? player.position 
      : 'F') as 'C' | 'LW' | 'RW' | 'F' | 'D' | 'G';
  }

  return {
    id: player.playerId,
    name: player.name,
    teamAbbrev: player.team,
    rating: rating,
    position: normalizedPosition as 'C' | 'LW' | 'RW' | 'F' | 'D' | 'G',
    toi: player.icetime.total,
    headshotUrl: player.headshotUrl,
    line_number: player.line_number,
    pair_number: player.pair_number,
    playerId: player.source.nhlId ? parseInt(player.source.nhlId, 10) : undefined,
  };
}

