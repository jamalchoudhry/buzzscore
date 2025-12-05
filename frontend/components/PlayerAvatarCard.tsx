interface PlayerAvatarCardProps {
  name: string;
  rating: number; // 0–10
  headshotUrl?: string;
  onClick?: () => void;
}

/**
 * Maps rating value to Tailwind color class for the rating badge.
 * Uses a gradient from red (poor) → orange → yellow → green (good) → purple (elite).
 */
const getRatingColorClass = (rating: number | null | undefined): string => {
  if (rating == null || Number.isNaN(rating)) {
    return 'bg-gray-600'; // fallback
  }

  if (rating >= 9.0) return 'bg-purple-600'; // purple "heat check" for elite games
  if (rating >= 7.0) return 'bg-emerald-500'; // strong game (green)
  if (rating >= 5.0) return 'bg-yellow-400';  // average-ish / ok (yellow)
  if (rating >= 3.0) return 'bg-orange-500';  // poor (orange)
  return 'bg-red-600';                        // very bad (red)
};

export default function PlayerAvatarCard({ name, rating, headshotUrl, onClick }: PlayerAvatarCardProps) {
  const ratingColorClass = getRatingColorClass(rating);

  return (
    <div 
      className={`flex flex-col items-center text-center ${onClick ? 'cursor-pointer hover:opacity-80 transition-opacity' : ''}`}
      onClick={onClick}
    >
      {/* Wrapper to position badge outside the clipped circle */}
      <div className="relative inline-block">
        {/* Circle container with overflow-hidden for clean circular crop */}
        <div className="w-20 h-20 rounded-full bg-black overflow-hidden">
          {/* Show headshot if available */}
          {headshotUrl ? (
            <img
              src={headshotUrl}
              alt={name}
              className="w-full h-full object-cover"
              onError={(e) => {
                // Fallback to pure black if image fails
                (e.currentTarget as HTMLImageElement).style.display = 'none';
              }}
            />
          ) : null}
        </div>

        {/* Rating badge positioned outside the circle, overlapping the edge */}
        <div
          className={`
            absolute top-0 right-0 z-10
            rounded-full px-2 py-1 min-w-[32px] text-center
            text-xs font-bold text-white leading-none
            shadow-lg border-2 border-white
            ${ratingColorClass}
          `}
          style={{
            transform: 'translate(25%, -25%)'
          }}
        >
          {rating > 0 ? rating.toFixed(1) : '—'}
        </div>
      </div>
      <div className="mt-2 max-w-[90px] leading-tight text-[10px] font-semibold tracking-wide uppercase">
        {name}
      </div>
    </div>
  );
}

