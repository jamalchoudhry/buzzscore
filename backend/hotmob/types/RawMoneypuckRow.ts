/**
 * Raw row structure from MoneyPuck API.
 * This represents the shape of data as it comes from MoneyPuck JSON before mapping.
 * 
 * Based on MoneyPuck API response structure from:
 * https://moneypuck.com/moneypuck/playerData/gameJson/{gameId}.json
 */
export type RawMoneypuckRow = {
  playerId?: string | number;
  playerName?: string;
  name?: string;
  team?: string;
  position?: string;
  
  // Individual expected goals and shot quality
  xGoals?: number;
  xg?: number; // Alternative field name
  shotQuality?: number;
  shots?: number;
  
  // On-ice expected goals
  onIce_xGoals?: number;
  onIce_xGoalsAgainst?: number;
  xGoalsFor?: number;
  xGoalsAgainst?: number;
  
  // On-ice advanced stats
  fenwick?: number;
  scoringChances?: number;
  highDangerChances?: number;
  hdcf?: number;
  scf?: number;
  
  // On-ice goals (for context)
  goalsFor?: number;
  goalsAgainst?: number;
  
  // Individual stats (if available)
  goals?: number;
  assists?: number;
  points?: number;

  // Goalie-oriented advanced stats (field names vary in MoneyPuck JSON; these
  // are intentionally permissive and may be populated by multiple aliases).
  xGoalsAgainst?: number;
  goalsAgainst?: number;
  goalsSavedAboveExpected?: number;

  xFreezes?: number;
  freezes?: number;
  reboundShotsAgainst?: number;

  shotsOnGoalAgainst?: number;
  unblockedShotAttemptsAgainst?: number;
  saves?: number;
  savePctOnGoal?: number;
  savePctUnblocked?: number;

  lowDangerShotAttemptsAgainst?: number;
  mediumDangerShotAttemptsAgainst?: number;
  highDangerShotAttemptsAgainst?: number;

  lowDangerXGoalsAgainst?: number;
  mediumDangerXGoalsAgainst?: number;
  highDangerXGoalsAgainst?: number;

  lowDangerGoalsAgainst?: number;
  mediumDangerGoalsAgainst?: number;
  highDangerGoalsAgainst?: number;

  reboundGoalsAgainst?: number;
  xGoalsAgainstBlockedByTeammates?: number;
};

