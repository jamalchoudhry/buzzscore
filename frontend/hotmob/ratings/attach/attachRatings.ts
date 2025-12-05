import type { PlayerGameStats } from "../../types/PlayerGameStats";
import { computePlayerCategoryRatings } from "../compute/computePlayerCategoryRatings";
import { computeOverallRating } from "../compute/computeOverallRating";

export type RatedPlayerGameStats = PlayerGameStats & {
  ratings: {
    es: number;
    shooting: number;
    defense: number;
    impact: number;
    overall: number;
  };
};

export function attachRatings(players: PlayerGameStats[]): RatedPlayerGameStats[] {
  return players.map((p) => {
    const cats = computePlayerCategoryRatings(p);
    const overall = computeOverallRating(cats);

    return {
      ...p,
      ratings: {
        ...cats,
        overall,
      },
    };
  });
}

