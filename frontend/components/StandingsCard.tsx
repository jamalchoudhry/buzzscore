import { StandingsRow } from '@/types';

interface StandingsCardProps {
  title: string;
  rows: StandingsRow[];
}

export default function StandingsCard({ title, rows }: StandingsCardProps) {
  return (
    <div className="rounded-3xl bg-neutral-200 shadow-sm flex p-4 min-h-[200px]">
      {/* Vertical title on the left */}
      <div className="flex items-center justify-center mr-4">
        <div
          className="text-2xl font-bold"
          style={{
            writingMode: 'vertical-rl',
            textOrientation: 'mixed',
          }}
        >
          {title}
        </div>
      </div>
      {/* Standings rows */}
      <div className="flex-1 space-y-3">
        {rows.length > 0 ? (
          rows.map((row) => (
            <div
              key={row.rank}
              className="flex items-center justify-between text-sm"
            >
              <span className="font-semibold w-6">{row.rank}</span>
              <span className="font-bold flex-1 text-center">{row.teamAbbrev}</span>
              <span className="text-xs w-16 text-right">{row.points} PTS</span>
              <span
                className={`px-2 py-1 rounded-full text-xs font-semibold ${
                  row.streakPositive
                    ? 'bg-green-500 text-white'
                    : 'bg-red-500 text-white'
                }`}
              >
                {row.streakLabel}
              </span>
            </div>
          ))
        ) : (
          <div className="text-xs text-neutral-500 italic">No data</div>
        )}
      </div>
    </div>
  );
}

