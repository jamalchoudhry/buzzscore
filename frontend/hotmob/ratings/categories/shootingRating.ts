import type { PlayerGameStats } from "../../types/PlayerGameStats";
import { normalize } from "../base/normalize";
import { clamp } from "../base/clamp";
import { weight } from "../base/weight";

/**
 * Calculates shooting rating.
 * Uses All Situations stats (shooting happens across all strengths),
 * but could be enhanced to weight PP shooting more heavily if desired.
 */
export function shootingRating(player: PlayerGameStats): number {
  const goals = player.individual?.goals ?? 0;
  const shots = player.individual?.shots ?? 0;
  
  // Use All Situations for xGF (shooting happens across all strengths)
  // Could optionally weight PP stats more if we want to emphasize power play shooting
  const allStats = player.onIceByStrength?.['ALL'] ?? player.onIce;
  const ppStats = player.onIceByStrength?.['PP'];
  
  // If PP stats available, weight them 30% (PP shooting is more valuable)
  const xgf = ppStats 
    ? (allStats?.xgf ?? 0) * 0.7 + (ppStats.xgf ?? 0) * 0.3
    : (allStats?.xgf ?? 0);
  
  // Using onIce xGF as proxy for individual shooting contribution
  // In reality, individual xG would be better but not available in current type
  const xgImpact = normalize(xgf, 0, 1.5);
  
  // Goals are weighted heavily
  const gImpact = normalize(goals, 0, 3);
  
  // Shot volume matters but less than quality/conversion
  const sImpact = normalize(shots, 0, 8);
  
  // Shooting percentage as a quality metric
  const shootingPct = shots > 0 ? goals / shots : 0;
  const sqImpact = normalize(shootingPct, 0, 1);

  const score =
    weight(gImpact, 0.35) +
    weight(xgImpact, 0.35) +
    weight(sImpact, 0.15) +
    weight(sqImpact, 0.15);

  return clamp(score);
}

