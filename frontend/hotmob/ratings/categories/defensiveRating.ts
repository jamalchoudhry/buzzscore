import type { PlayerGameStats } from "../../types/PlayerGameStats";
import { normalize } from "../base/normalize";
import { clamp } from "../base/clamp";

/**
 * Calculates defensive rating.
 * Uses 5v5 stats primarily (most defensive play happens at even strength),
 * but also considers PK stats if available (weighted 20%).
 */
export function defensiveRating(player: PlayerGameStats): number {
  const ev5v5Stats = player.onIceByStrength?.['EV5v5'];
  const pkStats = player.onIceByStrength?.['PK'];
  const allStats = player.onIceByStrength?.['ALL'] ?? player.onIce;
  
  // Primary: 5v5 stats (80% weight)
  // Secondary: PK stats if available (20% weight), otherwise use All Situations
  const primaryStats = ev5v5Stats ?? allStats;
  const secondaryStats = pkStats ?? allStats;
  
  const primaryCa = primaryStats?.ca ?? 0;
  const primaryXga = primaryStats?.xga ?? 0;
  const primaryHdcf = primaryStats?.hdcf ?? 0;
  const primaryHdca = primaryStats?.hdca ?? 0;
  
  const secondaryCa = secondaryStats?.ca ?? 0;
  const secondaryXga = secondaryStats?.xga ?? 0;
  const secondaryHdcf = secondaryStats?.hdcf ?? 0;
  const secondaryHdca = secondaryStats?.hdca ?? 0;
  
  // Weighted average: 80% primary (5v5), 20% secondary (PK or All)
  const ca = primaryCa * 0.8 + secondaryCa * 0.2;
  const xga = primaryXga * 0.8 + secondaryXga * 0.2;
  const hdcf = primaryHdcf * 0.8 + secondaryHdcf * 0.2;
  const hdca = primaryHdca * 0.8 + secondaryHdca * 0.2;

  const shotSuppression = normalize(40 - ca, 0, 40);
  const xgSuppression = normalize(2.5 - xga, 0, 2.5);
  const hdDiff = normalize(hdcf - hdca, -8, 8);

  const score =
    0.45 * shotSuppression +
    0.35 * xgSuppression +
    0.20 * hdDiff;

  return clamp(score);
}

