/**
 * API client for fetching data from the backend
 */

import type { GameEvent } from '../hotmob/types/GameEvent';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface GameSummary {
  id: string;
  homeAbbrev: string;
  awayAbbrev: string;
  homeScore: number;
  awayScore: number;
  status: string;
  date: string;
  homeLogoUrl?: string;
  awayLogoUrl?: string;
  season?: string;
  isLive?: boolean;
  period?: number;
  periodType?: string;
  timeRemaining?: string;
  startTime?: string; // Formatted start time (e.g., "7:00 PM")
}

export interface GoalEvent {
  period: number;
  timeRemaining: string;
  team: string;
  scorer: string;
  assists: string[];
  goalNumber: number;
}

export interface LiveGameData {
  gameId: string;
  homeTeam: {
    abbrev: string;
    name: string;
    score: number;
  };
  awayTeam: {
    abbrev: string;
    name: string;
    score: number;
  };
  gameState: string;
  isLive: boolean;
  period: number;
  periodType: string;
  timeRemaining: string;
}

export interface PlayerRating {
  id: string;
  name: string;
  teamAbbrev: string;
  rating: number;
  position: 'C' | 'LW' | 'RW' | 'F' | 'D' | 'G';
  toi?: number; // Time on ice
  headshotUrl?: string; // Player headshot image URL
  line_number?: number; // Line number for forwards (1, 2, 3, 4...)
  pair_number?: number; // Pair number for defense (1, 2, 3...)
  playerId?: number; // NHL API player ID for stats fetching
}

export interface StandingsRow {
  rank: number;
  teamAbbrev: string;
  points: number;
  streakLabel: string;
  streakPositive: boolean;
}

export async function fetchGames(): Promise<GameSummary[]> {
  try {
    const response = await fetch(`${API_BASE_URL}/games`);
    if (!response.ok) {
      throw new Error(`Failed to fetch games: ${response.statusText}`);
    }
    const data = await response.json();
    return data.games || [];
  } catch (error) {
    console.error('Error fetching games:', error);
    return [];
  }
}

export async function fetchGamePlayers(gameId: string, season?: string): Promise<PlayerRating[]> {
  try {
    const url = season 
      ? `${API_BASE_URL}/games/${gameId}/players?season=${season}`
      : `${API_BASE_URL}/games/${gameId}/players`;
    const response = await fetch(url);
    if (!response.ok) {
      throw new Error(`Failed to fetch players for game ${gameId}: ${response.statusText}`);
    }
    const data = await response.json();
    return data.players || [];
  } catch (error) {
    console.error(`Error fetching players for game ${gameId}:`, error);
    return [];
  }
}

export async function fetchStandings(): Promise<{ [division: string]: StandingsRow[] }> {
  try {
    const response = await fetch(`${API_BASE_URL}/standings`);
    if (!response.ok) {
      throw new Error(`Failed to fetch standings: ${response.statusText}`);
    }
    const data = await response.json();
    return data.divisions || {};
  } catch (error) {
    console.error('Error fetching standings:', error);
    return {};
  }
}

export async function fetchLiveGames(): Promise<GameSummary[]> {
  try {
    const response = await fetch(`${API_BASE_URL}/games/live`);
    if (!response.ok) {
      throw new Error(`Failed to fetch live games: ${response.statusText}`);
    }
    const data = await response.json();
    return data.games || [];
  } catch (error) {
    console.error('Error fetching live games:', error);
    return [];
  }
}

export async function fetchGameLive(gameId: string): Promise<LiveGameData | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/games/${gameId}/live`);
    if (!response.ok) {
      throw new Error(`Failed to fetch live game data: ${response.statusText}`);
    }
    return await response.json();
  } catch (error) {
    console.error(`Error fetching live game data for ${gameId}:`, error);
    return null;
  }
}

export interface GameEvents {
  gameId: number;
  events: GameEvent[];
  totalEvents: number;
  coordinateSystem: {
    rinkDimensions: { length: number; width: number; unit: string };
    center: number[];
    xAxis: string;
    yAxis: string;
  };
}

export interface GameEventsFilters {
  type?: string;
  period?: number;
  team?: string;
}

export async function fetchGameEvents(
  gameId: string,
  filters?: GameEventsFilters
): Promise<GameEvents> {
  const params = new URLSearchParams();
  if (filters?.type) params.append('type', filters.type);
  if (filters?.period) params.append('period', filters.period.toString());
  if (filters?.team) params.append('team', filters.team);

  const url = `${API_BASE_URL}/games/${gameId}/events${params.toString() ? `?${params.toString()}` : ''}`;
  const response = await fetch(url);

  if (!response.ok) {
    throw new Error(`Failed to fetch events for game ${gameId}: ${response.statusText}`);
  }

  return response.json();
}

export async function fetchGameGoals(gameId: string): Promise<GoalEvent[]> {
  try {
    const response = await fetch(`${API_BASE_URL}/games/${gameId}/goals`);
    if (!response.ok) {
      throw new Error(`Failed to fetch goals: ${response.statusText}`);
    }
    const data = await response.json();
    return data.goals || [];
  } catch (error) {
    console.error(`Error fetching goals for ${gameId}:`, error);
    return [];
  }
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
  };
  moneypuck?: {
    xg?: number;
    xgfPercent?: number;
    corsiForPercent?: number;
    fenwickForPercent?: number;
    pdo?: number;
    individualXg?: number;
    shotQuality?: number;
  };
}

export async function fetchPlayerStats(gameId: string, playerId: number): Promise<PlayerStats | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/games/${gameId}/players/${playerId}/stats`);
    if (!response.ok) {
      throw new Error(`Failed to fetch player stats: ${response.statusText}`);
    }
    return await response.json();
  } catch (error) {
    console.error(`Error fetching player stats for ${playerId} in game ${gameId}:`, error);
    return null;
  }
}

