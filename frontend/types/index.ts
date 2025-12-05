export interface GameSummary {
  id: string;
  homeAbbrev: string;
  awayAbbrev: string;
  homeLogoUrl?: string;
  awayLogoUrl?: string;
  homeScore: number;
  awayScore: number;
  status: string; // "Final" | "Live" | "Scheduled" | "Preview" | etc.
  date: string;
  isLive?: boolean;
  period?: number;
  periodType?: string;
  timeRemaining?: string;
  startTime?: string; // Formatted start time (e.g., "7:00 PM")
}

export interface PlayerRating {
  id: string;
  name: string;
  teamAbbrev: string;
  rating: number; // 0–10
  position: 'C' | 'LW' | 'RW' | 'F' | 'D' | 'G'; // Center, Left Wing, Right Wing, Forward, Defence, Goalie
  toi?: number; // Time on ice
  headshotUrl?: string; // Player headshot image URL
  line_number?: number; // Line number for forwards (1, 2, 3, 4...)
  pair_number?: number; // Pair number for defense (1, 2, 3...)
  playerId?: number; // NHL API player ID for stats fetching
}

export interface PlayerStats {
  playerId: number;
  playerName: string;
  teamAbbrev: string;
  position: string;
  nhlApi?: {
    goals?: number;
    assists?: number;
    points?: number;
    plusMinus?: number;
    shots?: number;
    toi?: string;
    pim?: number;
    faceoffWins?: number;
    faceoffLosses?: number;
    blockedShots?: number;
    hits?: number;
    takeaways?: number;
    giveaways?: number;
  };
  nst?: {
    toi?: number;
    toiEv?: number;
    toiPp?: number;
    toiPk?: number;
    cf?: number;
    ca?: number;
    cfPercent?: number;
    ff?: number;
    fa?: number;
    ffPercent?: number;
    sf?: number;
    sa?: number;
    sfPercent?: number;
    gf?: number;
    ga?: number;
    gfPercent?: number;
    xgf?: number;
    xga?: number;
    xgfPercent?: number;
    scf?: number;
    sca?: number;
    scfPercent?: number;
    hdcf?: number;
    hdca?: number;
    hdcfPercent?: number;
    pdo?: number;
    ixg?: number; // Individual Expected Goals (from NST, summed across all situations)
  };
  moneypuck?: {
      xg?: number;
      xgfPercent?: number;
      corsiForPercent?: number;
      fenwickForPercent?: number;
      pdo?: number;
      individualXg?: number;
      shotQuality?: number;
      // Note: MoneyPuck is only used for goalies now, skaters don't get MP data
    };
}

export interface StandingsRow {
  rank: number;
  teamAbbrev: string;
  points: number;
  streakLabel: string; // e.g. "2-0", "0-2"
  streakPositive: boolean;
}

