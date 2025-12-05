// Re-export shared GameEvent types from the frontend so backend and frontend
// use the same source of truth.

export type {
  GameEvent,
  StrengthState,
  EventKind,
  ScoreState,
} from '../../../frontend/hotmob/types/GameEvent';


