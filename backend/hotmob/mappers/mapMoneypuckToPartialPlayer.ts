import type { RawMoneypuckRow } from '../types/RawMoneypuckRow';

/**
 * Helper to safely convert a value to a number.
 */
function toNumber(value: unknown): number {
  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : 0;
  }
  if (typeof value === 'string') {
    const trimmed = value.trim();
    const n = parseFloat(trimmed);
    return Number.isFinite(n) ? n : 0;
  }
  return 0;
}

/**
 * Goalie-specific partial from MoneyPuck data.
 * Field names intentionally mirror conceptual goalie metrics; mapping uses
 * multiple possible JSON keys where necessary.
 */
export type MpGoaliePartial = {
  isGoalie: true;
  xGoalsAgainst: number | null;
  actualGoalsAgainst: number | null;
  goalsSavedAboveExpected: number | null;

  xFreezes: number | null;
  actualFreezes: number | null;
  reboundShotsAgainst: number | null;

  shotsOnGoalAgainst: number | null;
  unblockedShotAttempts: number | null;
  saves: number | null;
  savePctOnGoal: number | null;
  savePctUnblocked: number | null;

  lowDangerShotAttempts: number | null;
  mediumDangerShotAttempts: number | null;
  highDangerShotAttempts: number | null;

  lowDangerXGoals: number | null;
  mediumDangerXGoals: number | null;
  highDangerXGoals: number | null;

  lowDangerGoalsAgainst: number | null;
  mediumDangerGoalsAgainst: number | null;
  highDangerGoalsAgainst: number | null;

  reboundGoalsAgainst: number | null;
  xGoalsAgainstBlockedByTeammates: number | null;
};

/**
 * Partial PlayerGameStats from MoneyPuck data.
 * For skaters, focuses on xGoals, shotQuality, and on-ice advanced stats.
 * For goalies, carries a dedicated MpGoaliePartial.
 */
export type MoneypuckPartial = {
  name: string;
  playerId: string; // fallback key
  team: string;
  individual?: {
    xg: number;
    shots: number;
    shotQuality: number;
  };
  onIce?: {
    xgf: number;
    xga: number;
    scf: number;
    hdcf: number;
  };
  // Goalie-only fields
  isGoalie?: boolean;
  mpGoalie?: MpGoaliePartial;
};

/**
 * Converts a raw MoneyPuck row into a partial PlayerGameStats object.
 * Only maps fields that MoneyPuck provides - leaves merge logic to mergePlayerParts.
 * 
 * Focuses on:
 * - Individual: xGoals, shots, shotQuality
 * - On-ice: xGF, xGA, scoring chances, high-danger chances
 */
export function mapMoneypuckToPartialPlayer(row: RawMoneypuckRow): MoneypuckPartial {
  // Normalize name field (MoneyPuck may use playerName or name)
  const name = (row.playerName ?? row.name ?? '').trim();

  // Normalize playerId
  const playerId = row.playerId
    ? String(row.playerId)
    : `${(row.team ?? 'UNK').trim().toUpperCase()}::${name}`.toLowerCase();

  // Normalize team
  const team = (row.team ?? '').trim().toUpperCase() || 'UNK';

  const position = (row.position ?? '').toString().toUpperCase();
  const isGoalie =
    position === 'G' ||
    /GOALIE/i.test(row.position ?? '') ||
    /\bG\b/i.test(row.position ?? '');

  if (isGoalie) {
    const mpGoalie: MpGoaliePartial = {
      isGoalie: true,
      xGoalsAgainst: toNumber(row.xGoalsAgainst),
      actualGoalsAgainst: toNumber(row.goalsAgainst),
      goalsSavedAboveExpected: toNumber(row.goalsSavedAboveExpected),

      xFreezes: toNumber(row.xFreezes),
      actualFreezes: toNumber(row.freezes),
      reboundShotsAgainst: toNumber(row.reboundShotsAgainst),

      shotsOnGoalAgainst: toNumber(row.shotsOnGoalAgainst),
      unblockedShotAttempts: toNumber(row.unblockedShotAttemptsAgainst),
      saves: toNumber(row.saves),
      savePctOnGoal: toNumber(row.savePctOnGoal),
      savePctUnblocked: toNumber(row.savePctUnblocked),

      lowDangerShotAttempts: toNumber(row.lowDangerShotAttemptsAgainst),
      mediumDangerShotAttempts: toNumber(row.mediumDangerShotAttemptsAgainst),
      highDangerShotAttempts: toNumber(row.highDangerShotAttemptsAgainst),

      lowDangerXGoals: toNumber(row.lowDangerXGoalsAgainst),
      mediumDangerXGoals: toNumber(row.mediumDangerXGoalsAgainst),
      highDangerXGoals: toNumber(row.highDangerXGoalsAgainst),

      lowDangerGoalsAgainst: toNumber(row.lowDangerGoalsAgainst),
      mediumDangerGoalsAgainst: toNumber(row.mediumDangerGoalsAgainst),
      highDangerGoalsAgainst: toNumber(row.highDangerGoalsAgainst),

      reboundGoalsAgainst: toNumber(row.reboundGoalsAgainst),
      xGoalsAgainstBlockedByTeammates: toNumber(row.xGoalsAgainstBlockedByTeammates),
    };

    return {
      name,
      playerId,
      team,
      isGoalie: true,
      mpGoalie,
    };
  }

  // Skater: individual stats: xGoals, shots, shotQuality
  const xg = toNumber(row.xGoals ?? row.xg);
  const shots = toNumber(row.shots);
  const shotQuality = toNumber(row.shotQuality);

  // On-ice stats: xGF, xGA, scoring chances, high-danger chances
  const xgf = toNumber(row.onIce_xGoals ?? row.xGoalsFor ?? row.xgf);
  const xga = toNumber(row.onIce_xGoalsAgainst ?? row.xGoalsAgainst ?? row.xga);
  const scf = toNumber(row.scoringChances ?? row.scf);
  const hdcf = toNumber(row.highDangerChances ?? row.hdcf);

  return {
    name,
    playerId,
    team,
    individual: {
      xg,
      shots,
      shotQuality,
    },
    onIce: {
      xgf,
      xga,
      scf,
      hdcf,
    },
  };
}

