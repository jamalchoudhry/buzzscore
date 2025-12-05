// Shared game event types used by both backend and frontend.
// This provides a normalized view of play-by-play events that can be used
// for the Event Map, per-player summaries, and future rating enhancements.

export type StrengthState = 'EV5v5' | 'PP' | 'PK' | 'EV4v4' | 'EV3v3' | 'Other';

export type EventKind =
  | 'SHOT_ON_GOAL'
  | 'GOAL'
  | 'MISSED_SHOT'
  | 'BLOCKED_SHOT'
  | 'HIT'
  | 'TAKEAWAY'
  | 'GIVEAWAY'
  | 'PENALTY';

export type ScoreState = 'TIED' | 'LEADING' | 'TRAILING';

export interface GameEvent {
  // Core identity
  gameId: number;
  eventId: string | number;

  // Game context
  period: number;              // 1–5 (including OT)
  periodTime: string;          // "MM:SS" elapsed in period
  secondsElapsed: number;      // absolute seconds from start of game
  strength: StrengthState;     // e.g., EV5v5, PP, PK, etc.
  scoreState: ScoreState;      // score state for event team at this moment

  // Teams & players
  teamAbbrev: string;          // event team (e.g., "OTT")
  opponentAbbrev: string;      // opposing team
  primaryPlayerId?: number;    // shooter, hitter, penalized player, etc.
  secondaryPlayerId?: number;  // assister, player hit, drawn-by, etc.

  // Spatial info in feet (NHL rink coordinates)
  xCoord: number | null;
  yCoord: number | null;

  // Classification
  kind: EventKind;
  shotDanger?: 'LOW' | 'MEDIUM' | 'HIGH' | null;

  // -----------------------------------------------------------------------
  // Legacy / UI fields for backward compatibility with existing components.
  // These are currently provided by the backend event API and used by
  // the EventMap component for display and tooltips.
  // -----------------------------------------------------------------------

  /** Raw event type string from NHL (e.g. "goal", "shot-on-goal"). */
  type: string;

  /** Original typeDescKey from NHL (e.g. "GOAL", "SHOT-ON-GOAL"). */
  typeDescKey?: string;

  /** Time within the period as provided by the API (usually "MM:SS"). */
  timeInPeriod?: string;

  /** Time remaining in the period, if available. */
  timeRemaining?: string;

  /** Zone code from NHL (e.g. "OZ", "NZ", "DZ"). */
  zoneCode?: string;

  /** Team code from the backend API (alias of teamAbbrev). */
  team?: string;

  /** Human-readable player name for tooltips. */
  playerName?: string;

  /** Primary player ID as exposed by the backend event API. */
  playerId?: number;

  /** Free-form description string from the backend. */
  description?: string;
}


