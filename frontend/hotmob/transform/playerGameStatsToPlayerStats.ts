import type { PlayerGameStats, OnIceStats, StrengthSituation, GoalieStats } from '../types/PlayerGameStats';
import type { PlayerStats } from '@/types';

/**
 * Strength stats for UI display.
 * Maps strength situations to their on-ice stats with calculated percentages.
 * Includes TOI for each strength situation.
 */
export type UiStrengthStats = {
  all?: OnIceStats & { cfPercent?: number; xgfPercent?: number; sfPercent?: number; toi?: number };
  ev5v5?: OnIceStats & { cfPercent?: number; xgfPercent?: number; sfPercent?: number; toi?: number };
  pp?: OnIceStats & { cfPercent?: number; xgfPercent?: number; sfPercent?: number; toi?: number };
  pk?: OnIceStats & { cfPercent?: number; xgfPercent?: number; sfPercent?: number; toi?: number };
};

/**
 * Converts PlayerGameStats to PlayerStats format for PlayerInfoCard compatibility.
 * This adapter maps the new canonical data structure to the legacy PlayerStats shape
 * that the existing PlayerInfoCard component expects.
 * 
 * Now includes per-strength situation stats (All, 5v5, PP, PK).
 */
export function playerGameStatsToPlayerStats(player: PlayerGameStats): PlayerStats & { strengthStats?: UiStrengthStats; goalie?: GoalieStats | null; kind?: 'skater' | 'goalie' } {
  // Format TOI from minutes to MM:SS format for skaters (NHL API display)
  // Note: icetime.total is stored in minutes, so we need to convert to seconds first
  const formatToiFromMinutes = (minutes: number): string => {
    if (!minutes || minutes === 0) return '0:00';
    const totalSeconds = Math.round(minutes * 60); // Convert minutes to seconds
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  // Format TOI from seconds to MM:SS (for goalies)
  const formatToiFromSeconds = (seconds: number | null | undefined): string => {
    if (!seconds || seconds <= 0) return '—';
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };
  // Goalie branch: no NST on-ice stats or strength table
  if (player.position === 'G' && player.goalie) {
    const g = player.goalie;

    const goalieResult: PlayerStats & { strengthStats?: UiStrengthStats; goalie: GoalieStats | null; kind: 'goalie'; rating?: number } = {
      playerId: player.source.nhlId ? parseInt(player.source.nhlId, 10) : 0,
      playerName: player.name,
      teamAbbrev: player.team,
      position: 'G',
      nhlApi: {
        goals: 0,
        assists: 0,
        points: 0,
        plusMinus: undefined,
        shots: g.shotsAgainst,
        toi: formatToiFromSeconds(g.toiSeconds),
        pim: undefined,
        faceoffWins: undefined,
        faceoffLosses: undefined,
        blockedShots: undefined,
        hits: undefined,
        takeaways: undefined,
        giveaways: undefined,
      },
      nst: undefined,
      moneypuck: {
        xg: undefined,
        xgfPercent: undefined,
        corsiForPercent: undefined,
        fenwickForPercent: undefined,
        pdo: undefined,
        individualXg: undefined,
        shotQuality: undefined,
      },
      goalie: g,
      kind: 'goalie',
      rating: player.rating, // Include rating for badge display
    };

    return goalieResult;
  }

  // Skater branch (existing logic)

  // Helper to calculate percentages for on-ice stats
  function withPercents(stats?: OnIceStats): (OnIceStats & { cfPercent?: number; xgfPercent?: number; sfPercent?: number }) | undefined {
    if (!stats) return undefined;
    
    const cfTotal = stats.cf + stats.ca;
    const xgTotal = stats.xgf + stats.xga;
    const sfTotal = (stats.sf ?? 0) + (stats.sa ?? 0);
    
    return {
      ...stats,
      cfPercent: cfTotal > 0 ? (stats.cf / cfTotal) * 100 : undefined,
      xgfPercent: xgTotal > 0 ? (stats.xgf / xgTotal) * 100 : undefined,
      // Calculate SF% if not already provided or if we need to recalculate
      sfPercent: stats.sfPercent ?? (sfTotal > 0 ? ((stats.sf ?? 0) / sfTotal) * 100 : undefined),
    };
  }
  
  // Extract per-strength stats from onIceByStrength and calculate percentages
  const strengthStats: UiStrengthStats = {};
  if (player.onIceByStrength) {
    // Add TOI from icetime breakdown to each strength situation
    strengthStats.all = withPercents(player.onIceByStrength['ALL']);
    if (strengthStats.all) {
      strengthStats.all.toi = player.icetime.total;
    }
    
    strengthStats.ev5v5 = withPercents(player.onIceByStrength['EV5v5']);
    if (strengthStats.ev5v5) {
      strengthStats.ev5v5.toi = player.icetime.ev;
    }
    
    strengthStats.pp = withPercents(player.onIceByStrength['PP']);
    if (strengthStats.pp) {
      strengthStats.pp.toi = player.icetime.pp;
    }
    
    strengthStats.pk = withPercents(player.onIceByStrength['PK']);
    if (strengthStats.pk) {
      strengthStats.pk.toi = player.icetime.pk;
    }
    
    // DEBUG: Log strength stats for Lucas Raymond in game 20361
    if (player.gameId === '2025020361' && player.name.toLowerCase().includes('raymond')) {
      console.log(`[DEBUG Transform] ${player.name} strength stats:`, {
        all: strengthStats.all ? { cf: strengthStats.all.cf, ca: strengthStats.all.ca, cfPercent: strengthStats.all.cfPercent, toi: strengthStats.all.toi } : undefined,
        ev5v5: strengthStats.ev5v5 ? { cf: strengthStats.ev5v5.cf, ca: strengthStats.ev5v5.ca, cfPercent: strengthStats.ev5v5.cfPercent, toi: strengthStats.ev5v5.toi } : undefined,
        pp: strengthStats.pp ? { cf: strengthStats.pp.cf, ca: strengthStats.pp.ca, cfPercent: strengthStats.pp.cfPercent, toi: strengthStats.pp.toi } : undefined,
        pk: strengthStats.pk ? { cf: strengthStats.pk.cf, ca: strengthStats.pk.ca, cfPercent: strengthStats.pk.cfPercent, toi: strengthStats.pk.toi } : undefined,
      });
    }
  }
  
  // Use ALL situation stats as default, fallback to onIce (backward compatibility)
  const defaultOnIce = player.onIceByStrength?.['ALL'] ?? player.onIce;

  const result: PlayerStats & { headshotUrl?: string; strengthStats?: UiStrengthStats; rating?: number } = {
    playerId: player.source.nhlId ? parseInt(player.source.nhlId, 10) : 0,
    playerName: player.name,
    teamAbbrev: player.team,
    position: player.position,
    nhlApi: {
      goals: player.individual.goals ?? 0,
      assists: player.individual.assists ?? 0,
      points: player.individual.points ?? 0,
      plusMinus: player.individual.plusMinus,
      shots: player.individual.shots ?? 0,
      toi: formatToiFromMinutes(player.icetime.total),
      pim: player.individual.pim,
      faceoffWins: player.individual.faceoffWins,
      faceoffLosses: player.individual.faceoffLosses,
      blockedShots: player.individual.blockedShots,
      hits: player.individual.hits,
      takeaways: player.individual.takeaways,
      giveaways: player.individual.giveaways,
    },
    nst: {
      toi: player.icetime.total,
      toiEv: player.icetime.ev,
      toiPp: player.icetime.pp,
      toiPk: player.icetime.pk,
      cf: defaultOnIce?.cf ?? 0,
      ca: defaultOnIce?.ca ?? 0,
      cfPercent: defaultOnIce?.cfPercent,
      ff: defaultOnIce?.ff,
      fa: defaultOnIce?.fa,
      ffPercent: defaultOnIce?.ffPercent,
      sf: defaultOnIce?.sf,
      sa: defaultOnIce?.sa,
      sfPercent: defaultOnIce?.sfPercent,
      gf: defaultOnIce?.gf,
      ga: defaultOnIce?.ga,
      gfPercent: defaultOnIce?.gfPercent,
      xgf: defaultOnIce?.xgf ?? 0,
      xga: defaultOnIce?.xga ?? 0,
      xgfPercent: defaultOnIce?.xgfPercent,
      scf: defaultOnIce?.scf,
      sca: defaultOnIce?.sca,
      scfPercent: defaultOnIce?.scfPercent,
      hdcf: defaultOnIce?.hdcf,
      hdca: defaultOnIce?.hdca,
      hdcfPercent: defaultOnIce?.hdcfPercent,
      pdo: defaultOnIce?.pdo,
      // ixG: total individual expected goals (summed across all situations)
      ixg: player.individual.ixg,
    },
    moneypuck: {
      // MoneyPuck is only used for goalies now, skaters don't use MP data
      // This section is kept for backward compatibility but will be empty for skaters
      // Goalies will have MP data populated separately
    },
    headshotUrl: player.headshotUrl,
    strengthStats, // Add per-strength stats for UI display
    goalie: null,
    kind: 'skater',
    rating: player.rating, // Include rating for badge display
  };
  
  return result;
}

