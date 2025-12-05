import type { PlayerGameStats } from "../../types/PlayerGameStats";
import { normalize } from "../base/normalize";
import { clamp } from "../base/clamp";
import { weight } from "../base/weight";

/**
 * Calculates even strength rating using 5v5 stats specifically.
 * Falls back to All Situations stats if 5v5 data is not available.
 */
export function evenStrengthRating(player: PlayerGameStats): number {
  // Prefer 5v5 stats for even strength rating, fallback to All Situations
  const ev5v5Stats = player.onIceByStrength?.['EV5v5'];
  const allStats = player.onIceByStrength?.['ALL'] ?? player.onIce;
  
  // Use 5v5 if available, otherwise use All Situations
  const stats = ev5v5Stats ?? allStats;
  
  const cf = stats?.cf ?? 0;
  const ca = stats?.ca ?? 0;
  const xgf = stats?.xgf ?? 0;
  const xga = stats?.xga ?? 0;
  const scf = stats?.scf ?? 0;
  const sca = stats?.sca ?? 0;

  const cfImpact = normalize(cf - ca, -20, 20);
  const xgImpact = normalize(xgf - xga, -1.5, 1.5);
  const scImpact = normalize(scf - sca, -10, 10);

  const score =
    weight(cfImpact, 0.4) +
    weight(xgImpact, 0.4) +
    weight(scImpact, 0.2);

  return clamp(score);
}

