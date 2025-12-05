interface RatingBadgeProps {
  rating: number;
}

export default function RatingBadge({ rating }: RatingBadgeProps) {
  const getColorClass = (rating: number): string => {
    if (rating < 4.5) {
      return "bg-red-500";
    } else if (rating >= 4.5 && rating <= 7.5) {
      return "bg-green-500";
    } else {
      return "bg-blue-500";
    }
  };

  return (
    <div
      className={`w-6 h-6 rounded-full flex items-center justify-center text-[9px] font-bold text-white shadow-lg z-10 ${getColorClass(
        rating
      )}`}
    >
      {rating.toFixed(1)}
    </div>
  );
}

