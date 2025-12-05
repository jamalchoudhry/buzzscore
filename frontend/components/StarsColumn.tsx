interface Star {
  rank: 1 | 2 | 3;
  playerName: string;
  teamAbbrev: string;
}

interface StarsColumnProps {
  stars: Star[];
}

export default function StarsColumn({ stars }: StarsColumnProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-4">
      {stars.map(star => (
        <div key={star.rank} className="flex flex-col items-center text-center text-[10px] uppercase tracking-wide">
          <span className="text-yellow-400 text-2xl">★</span>
          <div className="mt-1">{star.rank === 1 ? '1st' : star.rank === 2 ? '2nd' : '3rd'} Star</div>
          <div className="mt-1 font-semibold">{star.playerName}</div>
          <div className="text-[9px] text-neutral-500">{star.teamAbbrev}</div>
        </div>
      ))}
    </div>
  );
}

