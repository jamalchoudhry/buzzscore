import type { PlayerGameStats } from '../../../frontend/hotmob/types/PlayerGameStats';

// Minimal team context for goalie ratings (can be expanded later)
export type TeamContext = {
  league_sv?: number;      // overall league save%
  league_ev_sv?: number;   // EV save%
  league_pp_sv?: number;   // PP save%
  league_pk_sv?: number;   // PK save%
};

/**
 * New 0-10 rating system centered at 5.5.
 * 
 * For skaters: Five buckets (All Situations, 5v5 Offence, 5v5 Defence, PP Offence, PK Defence)
 * For goalies: Game Score-inspired shot stopping model
 * 
 * Missing stats (null/undefined/NaN) are treated as 0, not penalized.
 */

// ============================================================================
// Shared Helpers
// ============================================================================

/**
 * Safe number: treat null/undefined/NaN as 0
 */
function n(value: number | null | undefined): number {
  return Number.isFinite(value as number) ? (value as number) : 0;
}

/**
 * Clamp final rating to [0, 10]
 */
function clampRating(value: number): number {
  return Math.max(0, Math.min(10, value));
}

/**
 * Convert minutes TOI (NST) to minutes (already in minutes) guard against 0
 */
function safeMinutes(toiMinutes: number | null | undefined): number {
  const v = n(toiMinutes);
  return v > 0 ? v : 0;
}

/**
 * Generic shot share helper: returns -1..+1
 */
function shotShare(cf: number, ca: number): number {
  const f = n(cf);
  const a = n(ca);
  const total = f + a;
  if (total <= 0) return 0;
  return (f - a) / total; // -1 .. +1
}

/**
 * TOI weighting helper: scales down contributions for low TOI samples.
 * 
 * Below fullImpactAt minutes, contributions are scaled down (especially < ~8–10 minutes).
 * At or above fullImpactAt, weight → 1 (full impact).
 * 
 * @param minutes - TOI in minutes
 * @param fullImpactAt - Minutes at which player gets full weight (1.0)
 * @param exponent - Exponent for scaling curve (< 1 for small TOI, →1 near fullImpactAt)
 * @returns Weight factor between 0 and 1
 */
function toiWeight(minutes: number, fullImpactAt: number, exponent = 1.1): number {
  const m = Math.max(0, minutes || 0);
  if (m <= 0) return 0;
  const ratio = Math.min(1, m / fullImpactAt);
  return Math.pow(ratio, exponent); // < 1 for small TOI, →1 near fullImpactAt
}

// ============================================================================
// Skater Rating Components
// ============================================================================

const BASE = 5.5; // new middle

/**
 * Boxscore Production Component
 * Explicitly rewards goals, assists, and shot volume.
 * A 4-point hat trick should yield ~+2.5 to +3.0 delta.
 */
function scoreBoxscoreProduction(player: PlayerGameStats, isDefenceman: boolean): number {
  const ind = player.individual || {};
  const goals = n(ind.goals);
  const assists = n(ind.assists);
  const shots = n(ind.shots);
  const totalMinutes = safeMinutes(player.icetime?.total);

  const points = goals + assists;

  // Slightly different weights for F vs D
  const goalWeight = isDefenceman ? 1.8 : 2.3;
  const assistWeight = isDefenceman ? 1.2 : 1.6;

  let raw =
    goals * goalWeight +
    assists * assistWeight +
    shots * 0.05; // small bump for shot volume

  // Bonus for multi-point games so 3–4 point nights really pop
  if (points >= 2) {
    raw += (points - 1) * (isDefenceman ? 0.6 : 0.9);
  }

  // Mild TOI scaling: we want a hat trick in 14–16 minutes to still crush.
  const w = toiWeight(totalMinutes, 16, 0.9);

  const SCALE = 0.75; // key knob: how much a point is worth overall
  let delta = raw * SCALE * w;

  // Clamp: huge games can give ~+3, really bad production ~-1.5
  if (delta > 3.0) delta = 3.0;
  if (delta < -1.5) delta = -1.5;

  return delta;
}

/**
 * All Situations – context term (NOT boxscore production)
 * Focuses on plus/minus, on-ice GF–GA, blocks, hits, penalties.
 * Goals/assists are handled separately in scoreBoxscoreProduction.
 */
function scoreAllSituationsSkater(player: PlayerGameStats, isDef: boolean): number {
  const ind = player.individual || {};
  const shots = n(ind.shots);
  const blocks = n(ind.blockedShots);
  const hits = n(ind.hits);
  const pimMins = n(ind.pim);
  const minorPens = pimMins / 2; // rough approximation
  const pm =
    ind.plusMinus != null
      ? n(ind.plusMinus)
      : n(player.onIce?.gf) - n(player.onIce?.ga);

  // Small context weights (no goals/assists here)
  const w = isDef
    ? { sog: 0.06, blk: 0.06, hit: 0.05, pm: 0.10, pen: -0.15 }
    : { sog: 0.08, blk: 0.04, hit: 0.06, pm: 0.10, pen: -0.15 };

  const raw =
    w.sog * shots +
    w.blk * blocks +
    w.hit * hits +
    w.pm * pm +
    w.pen * minorPens;

  // Apply TOI weighting: use total TOI, full impact at 18 minutes
  const totalMinutes = safeMinutes(player.icetime?.total);
  const w_toi = toiWeight(totalMinutes, 18, 1.2);

  const SCALE = 0.20;
  let delta = raw * SCALE * w_toi;

  if (delta > 1.2) delta = 1.2;
  if (delta < -1.2) delta = -1.2;

  return delta;
}

/**
 * 5v5 Offence
 * Reward players who drive chances and goals at 5v5
 */
function score5v5Offence(player: PlayerGameStats, isDef: boolean): number {
  const ev = player.onIceByStrength?.EV5v5;
  if (!ev) return 0;

  const toi = safeMinutes(player.icetime?.ev);
  if (toi < 3) return 0; // tiny sample: ignore

  const xgf = n(ev.xgf);
  const xga = n(ev.xga);
  const cf = n(ev.cf);
  const ca = n(ev.ca);

  const ind = player.individual || {};
  const goals = n(ind.goals);
  const assists = n(ind.assists);
  const shots = n(ind.shots);
  // Access individualXg from moneypuck if available (may not exist on PlayerGameStats yet)
  const ixg = n((player as any).moneypuck?.individualXg);

  // Baseline ~2.5 xGF/60 at 5v5 (team-level typical)
  const xgfPer60 = (xgf * 60) / Math.max(toi, 1e-6);
  const xgfRel = xgfPer60 - 2.5; // >0 is good

  const share = shotShare(cf, ca); // -1..+1

  const rawOff =
    // On-ice chance generation
    0.6 * xgfRel * (toi / 15) +
    0.6 * share * (toi / 15) +
    // Individual creation (goals/xG/assists/shots)
    0.4 * ixg +
    0.3 * goals +
    0.15 * assists +
    0.03 * shots;

  // Forwards rely more on 5v5 offence than D
  const POSITION_MULT = isDef ? 0.8 : 1.0;

  // Apply TOI weighting: full impact at 17 min (F) or 19 min (D)
  const evMins = safeMinutes(player.icetime?.ev);
  const fullImpactAt = isDef ? 19 : 17;
  const w_toi = toiWeight(evMins, fullImpactAt, 1.2);

  const SCALE = 0.45;
  let delta = rawOff * POSITION_MULT * SCALE * w_toi;

  // Cap extremes so one crazy stat line doesn't go nuclear.
  if (delta > 2.7) delta = 2.7;
  if (delta < -2.0) delta = -2.0;

  return delta;
}

/**
 * 5v5 Defence
 * Emphasize chance suppression and on-ice goal prevention
 */
function score5v5Defence(player: PlayerGameStats, isDef: boolean): number {
  const ev = player.onIceByStrength?.EV5v5;
  if (!ev) return 0;

  const toi = safeMinutes(player.icetime?.ev);
  if (toi < 3) return 0;

  const xga = n(ev.xga);
  const xgf = n(ev.xgf);
  const cf = n(ev.cf);
  const ca = n(ev.ca);
  const gf = n(ev.gf);
  const ga = n(ev.ga);

  const xgaPer60 = (xga * 60) / Math.max(toi, 1e-6);
  // Typical team xGA/60 at 5v5 ~2.5, lower is better
  const xgaDiff = 2.5 - xgaPer60;

  const share = shotShare(cf, ca); // positive = good

  const goalDiff = gf - ga;

  const rawDef =
    0.7 * xgaDiff * (toi / 15) + // main defensive driver
    0.5 * share * (toi / 15) + // being on the right side of chances
    0.2 * goalDiff; // scoreboard tilting in your minutes

  const POSITION_MULT = isDef ? 1.1 : 0.7; // D: defence is king; F: still matters

  // Apply TOI weighting: full impact at 17 min (F) or 19 min (D)
  const evMins = safeMinutes(player.icetime?.ev);
  const fullImpactAt = isDef ? 19 : 17;
  const w_toi = toiWeight(evMins, fullImpactAt, 1.2);

  const SCALE = 0.45;
  let delta = rawDef * POSITION_MULT * SCALE * w_toi;

  // Defence can swing both ways, but not infinitely.
  if (delta > 2.7) delta = 2.7;
  if (delta < -2.0) delta = -2.0;

  return delta;
}

/**
 * Powerplay Offence
 * Reward PP drivers, but not punish players who simply don't see PP time
 */
function scorePowerPlayOffence(player: PlayerGameStats, isDef: boolean): number {
  const pp = player.onIceByStrength?.PP;
  if (!pp) return 0;

  const toi = safeMinutes(player.icetime?.pp);
  if (toi < 0.5) return 0; // almost no PP time, ignore

  const xgf = n(pp.xgf);
  const gf = n(pp.gf);

  const ind = player.individual || {};
  const goals = n(ind.goals);
  const assists = n(ind.assists);
  const shots = n(ind.shots);
  const ixg = n((player as any).moneypuck?.individualXg);

  const xgfPer60 = (xgf * 60) / Math.max(toi, 1e-6);
  // PP baseline xGF/60 ~6; use 5.5 as "okay" threshold
  const xgfDiff = xgfPer60 - 5.5;

  const rawPP =
    0.7 * xgfDiff * (toi / 3) + // scaled for typical 2–3 mins
    0.4 * gf + // PP goals on-ice
    0.4 * goals +
    0.3 * assists +
    0.05 * shots +
    0.3 * ixg;

  const POSITION_MULT = isDef ? 0.7 : 1.0; // PP offence more critical for forwards

  // Apply TOI weighting: full impact at 4 minutes
  const ppMins = safeMinutes(player.icetime?.pp);
  const w_toi = toiWeight(ppMins, 4, 1.3);

  const SCALE = 0.30;
  let delta = rawPP * POSITION_MULT * SCALE * w_toi;

  // PP should be a bonus, not the entire rating.
  if (delta > 2.0) delta = 2.0;
  if (delta < -1.2) delta = -1.2;

  return delta;
}

/**
 * Penalty Kill Defence
 * Credit tough PK minutes and punish units getting torched
 */
function scorePenaltyKillDefence(player: PlayerGameStats, isDef: boolean): number {
  const pk = player.onIceByStrength?.PK;
  if (!pk) return 0;

  const toi = safeMinutes(player.icetime?.pk);
  if (toi < 0.5) return 0; // trivial PK time

  const xga = n(pk.xga);
  const gf = n(pk.gf);
  const ga = n(pk.ga);
  const cf = n(pk.cf);
  const ca = n(pk.ca);

  const xgaPer60 = (xga * 60) / Math.max(toi, 1e-6);
  // PK baseline xGA/60 much higher; treat ~7 as neutral; below better
  const xgaDiff = 7.0 - xgaPer60;

  const share = shotShare(cf, ca);

  const rawPK =
    0.7 * xgaDiff * (toi / 3) + // main defensive tilt
    0.4 * share * (toi / 3) +
    0.6 * gf - // SH goals are huge
    0.8 * ga; // PP goals against hurt

  const POSITION_MULT = isDef ? 1.0 : 0.6; // D carry more PK burden

  // Apply TOI weighting: full impact at 3 minutes (small minutes = heavy down-weight)
  const pkMins = safeMinutes(player.icetime?.pk);
  const w_toi = toiWeight(pkMins, 3, 1.3);

  const SCALE = 0.30;
  let delta = rawPK * POSITION_MULT * SCALE * w_toi;

  // PK can be positive or negative, but clamp the punishment.
  if (delta > 2.0) delta = 2.0;
  if (delta < -1.2) delta = -1.2;

  return delta;
}

/**
 * Skater Rating (Forwards & Defencemen)
 * 
 * Combines boxscore production (goals/assists) with underlying play (5v5, special teams, context).
 * Production can move rating by up to ~+3 on its own.
 * Underlying play adds another ±2–3 total.
 * This makes a 4-point hat trick with decent 5v5 numbers land ~8.5–10.
 */
function calcSkaterRating(player: PlayerGameStats): number {
  const pos = (player.position || '').toUpperCase();
  const isDefenceman = pos === 'D' || pos === 'LD' || pos === 'RD';

  // 1) Boxscore production (goals + assists + shots)
  const production = scoreBoxscoreProduction(player, isDefenceman);

  // 2) Underlying play in 5 buckets
  const all = scoreAllSituationsSkater(player, isDefenceman);
  const evOff = score5v5Offence(player, isDefenceman);
  const evDef = score5v5Defence(player, isDefenceman);
  const ppOff = scorePowerPlayOffence(player, isDefenceman);
  const pkDef = scorePenaltyKillDefence(player, isDefenceman);

  const evCore = evOff + evDef;
  const special = ppOff + pkDef;

  // Combine underlying play components
  const underlying =
    0.60 * evCore +   // 5v5 is king
    0.25 * special +  // special teams can move things but not dominate
    0.15 * all;        // all-situations = tiebreaker

  // Final rating: base + production + underlying
  const rating = BASE + production + underlying;

  return clampRating(rating); // clamp to [0, 10]
}

// ============================================================================
// Goalie Rating
// ============================================================================

/**
 * Goalie Rating
 * Game Score–like shot stopping model with workload and expected-goals ideas
 */
function calcGoalieRating(player: PlayerGameStats): number {
  const g = player.goalie;
  if (!g) return 5.5; // should not happen; treat as average

  const BASE = 5.5;

  const shots = n(g.shotsAgainst);
  const saves = n(g.saves);
  const ga = n(g.goalsAgainst);
  const toiSec = n(g.toiSeconds);
  const toi = toiSec / 3600; // hours, just for sanity if needed

  // Handle strength-specific stats (may be strings like "14/15" meaning saves/shots)
  const parseStrengthPair = (shotsVal: any, savesVal: any): { shots: number; saves: number } => {
    let shots = 0;
    let saves = 0;
    
    // If shots is a string like "14/15", parse it
    if (typeof shotsVal === 'string' && shotsVal.includes('/')) {
      const parts = shotsVal.split('/');
      saves = n(parseInt(parts[0], 10));
      shots = n(parseInt(parts[1], 10));
    } else {
      shots = n(shotsVal);
      saves = n(savesVal);
    }
    
    return { shots, saves };
  };

  const ev = parseStrengthPair(g.evShotsAgainst, g.evSaves);
  const pp = parseStrengthPair(g.ppShotsAgainst, g.ppSaves);
  const pk = parseStrengthPair(g.pkShotsAgainst, g.pkSaves);
  
  const evSA = ev.shots;
  const evSV = ev.saves;
  const ppSA = pp.shots;
  const ppSV = pp.saves;
  const pkSA = pk.shots;
  const pkSV = pk.saves;

  const xGA = n(g.xGoalsAgainst);
  const gsae = n(g.goalsSavedAboveExpected); // if we expose it; else xGA - ga
  const gsaLike = gsae || (xGA > 0 ? xGA - ga : 0);

  const savePct = shots > 0 ? saves / shots : 0;
  const evSavePct = evSA > 0 ? evSV / evSA : 0;
  const pkSavePct = pkSA > 0 ? pkSV / pkSA : 0;

  // Game Score–inspired core: -0.75*GA + 0.1*SV
  let raw = -0.75 * ga + 0.1 * saves;

  // Expected goals / GSAx bump
  raw += 0.7 * gsaLike;

  // Strength-specific shot-stopping vs baselines:
  // EV baseline ~0.920; PK baseline lower (~0.85)
  if (evSA > 0) {
    raw += 0.25 * (evSavePct - 0.920) * evSA;
  }
  if (pkSA > 0) {
    raw += 0.35 * (pkSavePct - 0.850) * pkSA;
  }

  // Slight reward for heavy workload with decent SV%
  if (shots >= 35 && savePct >= 0.920) {
    raw += 0.5;
  }

  // Map to rating delta
  const SCALE = 0.40; // Reduced from 0.45 to prevent excessive 10.0 ratings
  const delta = raw * SCALE;

  return clampRating(BASE + delta);
}

// ============================================================================
// Main Entry Point
// ============================================================================

/**
 * Calculate player rating based on position
 * Returns a number in [0, 10] range, centered at 5.5
 */
export function calcPlayerRating(player: PlayerGameStats): number {
  const pos = (player.position || '').toUpperCase();
  if (pos === 'G') {
    return calcGoalieRating(player);
  }
  return calcSkaterRating(player);
}

/**
 * Legacy compatibility: maintain the old ratePlayerGame API
 * but use the new calcPlayerRating internally
 */
export function ratePlayerGame(player: PlayerGameStats, ctx?: any): { rating: number; rawScore: number; position: string; breakdown: any } {
  const rating = calcPlayerRating(player);
  const pos = (player.position || '').toUpperCase();
  
  // For backward compatibility, return a breakdown structure
  // (simplified since we don't track individual bucket deltas in the new system)
  return {
    rating,
    rawScore: rating - BASE, // delta from baseline
    position: pos === 'G' ? 'G' : pos === 'D' || pos === 'LD' || pos === 'RD' ? 'D' : 'F',
    breakdown: {
      offence: 0, // Not tracked in new system
      defence: 0,
      territory: 0,
      discipline: 0,
      quality: 0,
      workload: 0,
      specialTeams: 0,
    },
  };
}
