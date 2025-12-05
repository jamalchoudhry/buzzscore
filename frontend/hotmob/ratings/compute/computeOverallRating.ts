import type { PlayerCategoryRatings } from "./computePlayerCategoryRatings";
import { clamp } from "../base/clamp";

export function computeOverallRating(cats: PlayerCategoryRatings): number {
  const score = (
    cats.es * 0.35 +
    cats.shooting * 0.25 +
    cats.impact * 0.25 +
    cats.defense * 0.15
  );
  return clamp(score);
}

