import type { PlayerGameStats } from "../../types/PlayerGameStats";
import { normalize } from "../base/normalize";
import { clamp } from "../base/clamp";

/**
 * Calculates on-ice impact rating.
 * Uses 5v5 stats primarily (weighted 70%), with All Situations as secondary (30%).
 * This gives more weight to even strength play while still considering special teams impact.
 */
export function onIceImpactRating(player: PlayerGameStats): number {
  const ev5v5Stats = player.onIceByStrength?.['EV5v5'];
  const allStats = player.onIceByStrength?.['ALL'] ?? player.onIce;
  
  // Weight 5v5 more heavily for impact, but include All Situations for special teams
  const ev5v5Xgf = ev5v5Stats?.xgf ?? 0;
  const ev5v5Xga = ev5v5Stats?.xga ?? 0;
  const allXgf = allStats?.xgf ?? 0;
  const allXga = allStats?.xga ?? 0;
  
  // Weighted average: 70% 5v5, 30% All Situations
  const xgf = ev5v5Stats ? (ev5v5Xgf * 0.7 + allXgf * 0.3) : allXgf;
  const xga = ev5v5Stats ? (ev5v5Xga * 0.7 + allXga * 0.3) : allXga;
  
  const goals = player.individual?.goals ?? 0;
  const assists = player.individual?.assists ?? 0;

  const xgDiff = normalize(xgf - xga, -2, 2);
  const pointImpact = normalize(goals + assists, 0, 4);

  const score = xgDiff * 0.7 + pointImpact * 0.3;
  return clamp(score);
}

