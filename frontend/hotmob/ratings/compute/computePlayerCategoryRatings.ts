import type { PlayerGameStats } from "../../types/PlayerGameStats";
import { evenStrengthRating } from "../categories/evenStrengthRating";
import { shootingRating } from "../categories/shootingRating";
import { defensiveRating } from "../categories/defensiveRating";
import { onIceImpactRating } from "../categories/onIceImpactRating";

export type PlayerCategoryRatings = {
  es: number;
  shooting: number;
  defense: number;
  impact: number;
};

export function computePlayerCategoryRatings(player: PlayerGameStats): PlayerCategoryRatings {
  return {
    es: evenStrengthRating(player),
    shooting: shootingRating(player),
    defense: defensiveRating(player),
    impact: onIceImpactRating(player),
  };
}

