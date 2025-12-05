/**
 * Lightweight game metadata for header/score display.
 */
export type GameMeta = {
  gameId: string;
  date: string; // ISO string
  status: string; // e.g. "FINAL", "LIVE", "SCHEDULED", "IN PROGRESS"
  homeTeam: string; // Team abbreviation
  awayTeam: string; // Team abbreviation
  homeScore?: number;
  awayScore?: number;
  homeLogoUrl?: string;
  awayLogoUrl?: string;
  isLive?: boolean;
  period?: number;
  periodType?: string;
  timeRemaining?: string;
  startTime?: string; // Formatted start time (e.g., "7:00 PM")
  season?: string;
};

