/**
 * Raw game structure from NHL Stats API boxscore endpoint.
 * This represents the shape of data as it comes from statsapi.web.nhl.com/api/v1/game/{gameId}/boxscore
 */
export type RawNhlGame = {
  gameData?: {
    game?: {
      pk: number;
      season: string;
      type: string;
    };
    datetime?: {
      dateTime?: string;
      officialDate?: string;
    };
    status?: {
      abstractGameState?: string;
      detailedState?: string;
      codedGameState?: string;
    };
  };
  liveData?: {
    boxscore?: {
      teams: {
        home: NhlTeamBoxscore;
        away: NhlTeamBoxscore;
      };
    };
    linescore?: {
      currentPeriod?: number;
      currentPeriodType?: string;
      currentPeriodTimeRemaining?: string;
      teams: {
        home: { goals?: number };
        away: { goals?: number };
      };
    };
  };
  // Legacy format for backwards compatibility
  teams?: {
    home: NhlTeamBoxscore;
    away: NhlTeamBoxscore;
  };
  gameDate?: string;
  gameState?: string;
  homeTeam?: {
    id?: number;
    abbrev?: string;
    name?: string;
    score?: number;
  };
  awayTeam?: {
    id?: number;
    abbrev?: string;
    name?: string;
    score?: number;
  };
  players?: Array<{
    playerId: number;
    firstName: string;
    lastName: string;
    teamAbbrev: string;
    position: string;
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
  }>;
  period?: number;
  periodType?: string;
  timeRemaining?: string;
};

export type NhlTeamBoxscore = {
  team: {
    id: number;
    name: string;
    abbreviation?: string;
    abbrev?: string;
  };
  teamStats?: {
    teamSkaterStats?: {
      goals?: number;
      hits?: number;
      pim?: number;
      shots?: number;
    };
  };
  players: {
    [key: string]: {
      person: {
        id: number;
        fullName: string;
      };
      position: {
        code?: string;
        abbreviation?: string;
        name?: string;
      };
      stats?: {
        skaterStats?: {
          timeOnIce?: string;
          assists?: number;
          goals?: number;
          shots?: number;
          hits?: number;
          powerPlayGoals?: number;
          powerPlayAssists?: number;
          penaltyMinutes?: number;
          faceOffWins?: number;
          faceoffWins?: number;
          faceOffTaken?: number;
          faceoffsTaken?: number;
          takeaways?: number;
          giveaways?: number;
          shortHandedGoals?: number;
          shortHandedAssists?: number;
          blocked?: number;
          plusMinus?: number;
          evenTimeOnIce?: string;
          powerPlayTimeOnIce?: string;
          shortHandedTimeOnIce?: string;
        };
        goalieStats?: {
          timeOnIce?: string;
          shots?: number;
          saves?: number;
          powerPlayShots?: number;
          powerPlaySaves?: number;
          shortHandedShots?: number;
          shortHandedSaves?: number;
          evenShots?: number;
          evenSaves?: number;
          decision?: string;
        };
      };
    };
  };
};

