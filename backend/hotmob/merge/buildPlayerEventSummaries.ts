import type { GameEvent } from '../types/GameEvent';
import type { PlayerEventSummary } from '../../../frontend/hotmob/types/PlayerGameStats';

/**
 * Build per-player event summaries from a list of GameEvent objects.
 *
 * This aggregates key counts by strength and event kind. It currently
 * attributes events to the primary player only (we don't yet track
 * full on-ice context for "against" metrics, so those remain zero).
 */
export function buildPlayerEventSummaries(
  events: GameEvent[]
): Map<number, PlayerEventSummary> {
  const summaries = new Map<number, PlayerEventSummary>();

  const ensure = (id: number): PlayerEventSummary => {
    let existing = summaries.get(id);
    if (!existing) {
      existing = {
        totalEvents: 0,
        shotAttemptsAll: 0,
        shotsOnGoalAll: 0,
        goalsAll: 0,
        hitsGivenAll: 0,
        hitsTakenAll: 0,
        takeaways: 0,
        giveaways: 0,
        penaltiesTaken: 0,
        penaltiesDrawn: 0,
        ev5v5ShotAttemptsFor: 0,
        ev5v5ShotsOnGoalFor: 0,
        ev5v5GoalsFor: 0,
        ev5v5ShotAttemptsAgainst: 0,
        ev5v5GoalsAgainst: 0,
        ppShotAttemptsFor: 0,
        ppGoalsFor: 0,
        pkShotAttemptsAgainst: 0,
        pkGoalsAgainst: 0,
      };
      summaries.set(id, existing);
    }
    return existing;
  };

  for (const e of events) {
    const primaryId = e.primaryPlayerId ?? e.playerId;
    const secondaryId = e.secondaryPlayerId;
    if (!primaryId || !Number.isFinite(primaryId)) continue;

    const s = ensure(primaryId);
    s.totalEvents += 1;

    const isEv5v5 = e.strength === 'EV5v5';
    const isPP = e.strength === 'PP';
    const isPK = e.strength === 'PK';

    switch (e.kind) {
      case 'SHOT_ON_GOAL':
      case 'MISSED_SHOT':
      case 'BLOCKED_SHOT': {
        s.shotAttemptsAll += 1;
        if (e.kind === 'SHOT_ON_GOAL') {
          s.shotsOnGoalAll += 1;
        }
        if (isEv5v5) {
          s.ev5v5ShotAttemptsFor += 1;
          if (e.kind === 'SHOT_ON_GOAL') {
            s.ev5v5ShotsOnGoalFor += 1;
          }
        }
        if (isPP) {
          s.ppShotAttemptsFor += 1;
        }
        break;
      }

      case 'GOAL': {
        s.goalsAll += 1;
        s.shotAttemptsAll += 1;
        s.shotsOnGoalAll += 1;
        if (isEv5v5) {
          s.ev5v5GoalsFor += 1;
          s.ev5v5ShotAttemptsFor += 1;
          s.ev5v5ShotsOnGoalFor += 1;
        }
        if (isPP) {
          s.ppGoalsFor += 1;
          s.ppShotAttemptsFor += 1;
        }
        break;
      }

      case 'HIT': {
        s.hitsGivenAll += 1;
        if (secondaryId && Number.isFinite(secondaryId)) {
          const victim = ensure(secondaryId);
          victim.hitsTakenAll += 1;
        }
        break;
      }

      case 'TAKEAWAY': {
        s.takeaways += 1;
        break;
      }

      case 'GIVEAWAY': {
        s.giveaways += 1;
        break;
      }

      case 'PENALTY': {
        s.penaltiesTaken += 1;
        if (secondaryId && Number.isFinite(secondaryId)) {
          const drawn = ensure(secondaryId);
          drawn.penaltiesDrawn += 1;
        }
        break;
      }

      default:
        break;
    }

    // Note: ev5v5ShotAttemptsAgainst / ev5v5GoalsAgainst and PK/PP "against" fields
    // require full on-ice context (who was on the ice for the opposing team).
    // Until we track full shift data, these remain at 0 by design.
  }

  return summaries;
}


