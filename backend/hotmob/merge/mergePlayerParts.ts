import type {
  PlayerGameStats,
  OnIceStats,
  GoalieStats,
} from '../../../frontend/hotmob/types/PlayerGameStats';
import type { StrengthSituation } from '../types/RawNstRow';
import type { NstOnIcePartial, NstIndividualPartial } from '../mappers/mapNstToPartialPlayer';
import type { MoneypuckPartial } from '../mappers/mapMoneypuckToPartialPlayer';
import type { NhlPartial } from '../mappers/mapNhlToPartialPlayer';
import { normalizePosition, type PlayerPosition } from '../util/normalizePosition';
import { normalizeTeam } from '../util/normalizeTeam';

/**
 * Merges partial player data from multiple sources into a complete PlayerGameStats object.
 * 
 * NST is now split into on-ice and individual partials to avoid mixing stats.
 * Priority: NST on-ice > MoneyPuck > NHL for on-ice stats; NHL > NST individual > MoneyPuck for individual stats.
 * 
 * Now supports per-strength situation stats (ALL, EV5v5, PP, PK).
 */
export function mergePlayerParts(
  gameId: string,
  nstOnIce: NstOnIcePartial | null,
  nstOnIceBySituation: Map<StrengthSituation, NstOnIcePartial> | null,
  nstIndividual: NstIndividualPartial | null,
  mp: MoneypuckPartial | null,
  nhl: NhlPartial | null
): PlayerGameStats {
  // SPECIAL CASE: Goalies are sourced from NHL (and MoneyPuck for advanced stats).
  // NST never supplies goalie rows (they are filtered out earlier).
  const isGoalie = (nhl && nhl.isGoalie) || normalizePosition(nhl?.position) === 'G';

  if (isGoalie && nhl?.nhlGoalie) {
    const nhlG = nhl.nhlGoalie;

    // MoneyPuck advanced goalie metrics (if available via MpGoaliePartial)
    const mpG = mp?.mpGoalie;

    const goalie: GoalieStats = {
      isGoalie: true,
      saves: nhlG.saves,
      shotsAgainst: nhlG.shotsAgainst,
      savePct: nhlG.savePct,
      goalsAgainst: nhlG.goalsAgainst,
      decision: nhlG.decision,
      toiSeconds: nhlG.toiSeconds,
      evShotsAgainst: nhlG.evShotsAgainst,
      evSaves: nhlG.evSaves,
      ppShotsAgainst: nhlG.ppShotsAgainst,
      ppSaves: nhlG.ppSaves,
      pkShotsAgainst: nhlG.pkShotsAgainst,
      pkSaves: nhlG.pkSaves,
      xGoalsAgainst: mpG?.xGoalsAgainst ?? null,
      actualGoalsAgainst: mpG?.actualGoalsAgainst ?? null,
      goalsSavedAboveExpected: mpG?.goalsSavedAboveExpected ?? null,
      xFreezes: mpG?.xFreezes ?? null,
      actualFreezes: mpG?.actualFreezes ?? null,
      reboundShotsAgainst: mpG?.reboundShotsAgainst ?? null,
      shotsOnGoalAgainst: mpG?.shotsOnGoalAgainst ?? null,
      unblockedShotAttempts: mpG?.unblockedShotAttempts ?? null,
      mpSaves: mpG?.saves ?? null,
      savePctOnGoal: mpG?.savePctOnGoal ?? null,
      savePctUnblocked: mpG?.savePctUnblocked ?? null,
      lowDangerShotAttempts: mpG?.lowDangerShotAttempts ?? null,
      mediumDangerShotAttempts: mpG?.mediumDangerShotAttempts ?? null,
      highDangerShotAttempts: mpG?.highDangerShotAttempts ?? null,
      lowDangerXGoals: mpG?.lowDangerXGoals ?? null,
      mediumDangerXGoals: mpG?.mediumDangerXGoals ?? null,
      highDangerXGoals: mpG?.highDangerXGoals ?? null,
      lowDangerGoalsAgainst: mpG?.lowDangerGoalsAgainst ?? null,
      mediumDangerGoalsAgainst: mpG?.mediumDangerGoalsAgainst ?? null,
      highDangerGoalsAgainst: mpG?.highDangerGoalsAgainst ?? null,
      reboundGoalsAgainst: mpG?.reboundGoalsAgainst ?? null,
      xGoalsAgainstBlockedByTeammates: mpG?.xGoalsAgainstBlockedByTeammates ?? null,
    };

    const name = nhl.name;
    const team = normalizeTeam(nhl.team) ?? 'UNK';
    const position: PlayerPosition = 'G';
    const playerId = nhl.playerId ?? `${team}::${name}`.toLowerCase();

    const source = {
      nstId: undefined,
      moneypuckId: mp?.playerId,
      nhlId: nhl.playerId ?? playerId,
      espnId: undefined,
    };

    // Generate headshot URL from NHL player ID
    const nhlPlayerId = source.nhlId;
    const headshotUrl = nhlPlayerId 
      ? `https://assets.nhle.com/mugs/nhl/latest/${nhlPlayerId}.png`
      : undefined;

    return {
      gameId,
      playerId,
      name,
      team,
      position,
      rating: 0,
      // Keep icetime in minutes for compatibility, derive from goalie.toiSeconds
      icetime: {
        ev: 0,
        pp: 0,
        pk: 0,
        total: nhlG.toiSeconds / 60,
      },
      onIceByStrength: {},
      onIce: undefined,
      individual: {
        goals: 0,
        assists: 0,
        points: 0,
        shots: 0,
      },
      source,
      headshotUrl,
      line_number: undefined,
      pair_number: undefined,
      goalie,
    };
  }

  // Determine best source for each field
  // Prefer NHL for identity fields (team, position, playerId) as it's authoritative
  // Fallback to NST, then MoneyPuck when NHL is unavailable
  const name =
    nstOnIce?.name ??
    nhl?.name ??
    mp?.name ??
    // Fallback: if we have NST individual, we can infer name from playerKey
    (nstIndividual ? 'Unknown' : 'Unknown');

  // Team resolution: NHL → NST → MP → "UNK"
  // Normalize teams to ensure they're valid 3-letter codes
  const nhlTeam = normalizeTeam(nhl?.team);
  const nstTeam = normalizeTeam(nstOnIce?.team);
  const mpTeam = normalizeTeam(mp?.team);
  const team = nhlTeam ?? nstTeam ?? mpTeam ?? 'UNK';

  // Position resolution: NHL → NST on-ice → NST individual → "F"
  // Use normalizePosition to ensure only valid canonical positions pass through
  const nhlPos = normalizePosition(nhl?.position);
  const nstOnIcePos = normalizePosition(nstOnIce?.position);
  // Note: NST individual doesn't have position, so we don't check it
  const position: PlayerPosition = nhlPos ?? nstOnIcePos ?? 'F';

  // Player ID: NHL → MP → NST
  const playerId =
    nhl?.playerId ??
    mp?.playerId ??
    nstOnIce?.playerId ??
    `${team}::${name}`.toLowerCase();

  // Build onIceByStrength from NST per-situation data
  const onIceByStrength: Partial<Record<StrengthSituation, OnIceStats>> = {};
  
  // Aggregate icetime across all situations
  // Each situation's partial has icetime.total = TOI for that specific situation
  let totalEv = 0, totalPp = 0, totalPk = 0, totalToi = 0;
  let hasAllSituation = false;
  
  if (nstOnIceBySituation && nstOnIceBySituation.size > 0) {
    // Build onIceByStrength from all available situations
    nstOnIceBySituation.forEach((partial, situation) => {
      onIceByStrength[situation] = partial.onIce;
      
      // Each situation's icetime.total contains the TOI for THAT specific situation
      const situationToi = partial.icetime.total; // TOI in minutes
      
      if (situation === 'EV5v5') {
        // EV5v5 TOI directly from this situation's total
        totalEv = situationToi;
      } else if (situation === 'PP') {
        // PP TOI directly from this situation's total
        totalPp = situationToi;
      } else if (situation === 'PK') {
        // PK TOI directly from this situation's total
        totalPk = situationToi;
      } else if (situation === 'ALL') {
        // ALL situation contains total TOI across all strengths
        hasAllSituation = true;
        totalToi = situationToi;
        // Note: ALL situation doesn't break down ev/pp/pk, so we'll use specific situations if available
      }
    });
    
    // Calculate total TOI:
    // - If we have ALL situation, use it as authoritative total
    // - Otherwise, sum ev + pp + pk from specific situations
    if (hasAllSituation) {
      // Use ALL situation's total, which is authoritative
      // totalToi is already set above
      
      // If we have specific situations, use them for breakdown; otherwise ALL dominates
      // For now, keep ev/pp/pk as-is from specific situations (may not sum to total)
    } else {
      // No ALL situation - calculate total from specific situations
      totalToi = totalEv + totalPp + totalPk;
    }
  }
  
  // Merge ice time (prefer aggregated NST per-situation, fallback to single NST partial, then NHL)
  const icetime =
    (totalToi > 0 || totalEv > 0 || totalPp > 0 || totalPk > 0)
      ? {
          ev: totalEv || nstOnIce?.icetime.ev || 0,
          pp: totalPp || nstOnIce?.icetime.pp || 0,
          pk: totalPk || nstOnIce?.icetime.pk || 0,
          // Total: prefer aggregated per-situation total, then ALL situation, then single partial
          total: totalToi || nstOnIce?.icetime.total || nhl?.icetime?.total || 0,
        }
      : nstOnIce?.icetime ??
        nhl?.icetime ?? {
          ev: 0,
          pp: 0,
          pk: 0,
          total: 0,
        };

  // Merge on-ice stats for ALL situation (backward compatibility)
  // Use ALL situation if available, otherwise use the best single partial
  const nstOnIceStats = onIceByStrength['ALL'] ?? nstOnIce?.onIce;
  const mpOnIceStats = mp?.onIce;
  const onIce: OnIceStats = {
    // Base stats from NST (if available)
    cf: nstOnIceStats?.cf ?? 0,
    ca: nstOnIceStats?.ca ?? 0,
    // xGF/xGA: prefer NST, fallback to MP
    xgf: nstOnIceStats?.xgf ?? mpOnIceStats?.xgf ?? 0,
    xga: nstOnIceStats?.xga ?? mpOnIceStats?.xga ?? 0,
    // Scoring chances: prefer NST, fallback to MP
    scf: nstOnIceStats?.scf ?? mpOnIceStats?.scf ?? 0,
    hdcf: nstOnIceStats?.hdcf ?? mpOnIceStats?.hdcf ?? 0,
    // Optional percentage fields from NST
    cfPercent: nstOnIceStats?.cfPercent,
    xgfPercent: nstOnIceStats?.xgfPercent,
    ffPercent: nstOnIceStats?.ffPercent,
    sfPercent: nstOnIceStats?.sfPercent,
    gfPercent: nstOnIceStats?.gfPercent,
    scfPercent: nstOnIceStats?.scfPercent,
    hdcfPercent: nstOnIceStats?.hdcfPercent,
    pdo: nstOnIceStats?.pdo,
    // Optional fields from NST
    ff: nstOnIceStats?.ff,
    fa: nstOnIceStats?.fa,
    sf: nstOnIceStats?.sf,
    sa: nstOnIceStats?.sa,
    gf: nstOnIceStats?.gf,
    ga: nstOnIceStats?.ga,
    sca: nstOnIceStats?.sca,
    hdca: nstOnIceStats?.hdca,
  };

  // Merge individual stats
  // Use MP for xGoals + shotQuality (if MP missing, fallback to NST/NHL)
  const nstIndividualStats = nstIndividual?.individual;
  const nhlIndividualStats = nhl?.individual;
  const mpIndividualStats = mp?.individual;

  const individual = {
    // Goals/assists/points: prefer NHL, fallback to NST, then MP
    goals: nhlIndividualStats?.goals ?? nstIndividualStats?.goals ?? 0,
    assists: nhlIndividualStats?.assists ?? nstIndividualStats?.assists ?? 0,
    points:
      nhlIndividualStats?.points ??
      nstIndividualStats?.points ??
      ((nhlIndividualStats?.goals ?? 0) + (nhlIndividualStats?.assists ?? 0) ||
        (nstIndividualStats?.goals ?? 0) + (nstIndividualStats?.assists ?? 0) ||
        0),
    // Shots: prefer NST, fallback to NHL (MP no longer used for skaters)
    shots: nstIndividualStats?.shots ?? nhlIndividualStats?.shots ?? 0,
    // ixG: prefer NST (scraped from individual stats tables per situation, summed)
    ixg: nstIndividualStats?.ixg,
    // Optional fields
    plusMinus: nhlIndividualStats?.plusMinus ?? nstIndividualStats?.plusMinus,
    pim: nhlIndividualStats?.pim ?? nstIndividualStats?.pim,
    faceoffWins: nhlIndividualStats?.faceoffWins ?? nstIndividualStats?.faceoffWins,
    faceoffLosses: nhlIndividualStats?.faceoffLosses ?? nstIndividualStats?.faceoffLosses,
    blockedShots: nhlIndividualStats?.blockedShots ?? nstIndividualStats?.blockedShots,
    hits: nhlIndividualStats?.hits ?? nstIndividualStats?.hits,
    takeaways: nhlIndividualStats?.takeaways ?? nstIndividualStats?.takeaways,
    giveaways: nhlIndividualStats?.giveaways ?? nstIndividualStats?.giveaways,
  };

  // Preserve MP's xg and shotQuality if available (for rating system)
  // These are MP-specific advanced stats that complement the standard individual stats

  // Merge source IDs
  const source = {
    nstId: nstOnIce?.playerId,
    moneypuckId: mp?.playerId,
    nhlId: nhl?.playerId ?? playerId,
    espnId: undefined, // TODO: Add ESPN mapping if needed
  };

  // Generate headshot URL from NHL player ID
  const nhlPlayerId = source.nhlId;
  const headshotUrl = nhlPlayerId 
    ? `https://assets.nhle.com/mugs/nhl/latest/${nhlPlayerId}.png`
    : undefined;

  // Rating will be calculated later by the rating system
  // For now, set to 0 (backend will calculate)
  const rating = 0;

  return {
    gameId,
    playerId,
    name,
    team,
    position,
    rating,
    icetime,
    onIceByStrength,
    onIce, // Convenience alias for ALL situation (backward compatibility)
    individual,
    source,
    headshotUrl,
  };
}

