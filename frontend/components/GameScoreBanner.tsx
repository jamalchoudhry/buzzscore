'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { GameSummary, GoalEvent } from '@/types';
import { fetchGameGoals } from '@/lib/api';

interface GameScoreBannerProps {
  game: GameSummary;
  size?: 'large' | 'small';
  clickable?: boolean;
}

export default function GameScoreBanner({
  game,
  size = 'large',
  clickable = true,
}: GameScoreBannerProps) {
  const [expanded, setExpanded] = useState(false);
  const [goals, setGoals] = useState<GoalEvent[]>([]);
  const [loadingGoals, setLoadingGoals] = useState(false);

  const isLive = game.isLive || game.status === 'LIVE' || game.status === 'IN PROGRESS';

  useEffect(() => {
    if (expanded && isLive) {
      loadGoals();
      // Poll for new goals every 10 seconds when expanded
      const interval = setInterval(loadGoals, 10000);
      return () => clearInterval(interval);
    }
  }, [expanded, isLive, game.id]);

  async function loadGoals() {
    if (loadingGoals) return;
    setLoadingGoals(true);
    try {
      const gameGoals = await fetchGameGoals(game.id);
      setGoals(gameGoals);
    } catch (error) {
      console.error('Error loading goals:', error);
    } finally {
      setLoadingGoals(false);
    }
  }

  const scoreSize = size === 'large' ? 'text-6xl' : 'text-2xl';
  const padding = size === 'large' ? 'p-6' : 'p-2';
  const textSize = size === 'large' ? 'text-2xl' : 'text-sm';
  const containerClass = clickable
    ? 'cursor-pointer hover:bg-neutral-300 transition-colors'
    : '';

  // Build period display - don't show "LIVE" as status if game is live (we show badge separately)
  const periodDisplay = game.period && game.timeRemaining 
    ? `P${game.period} ${game.timeRemaining}`
    : (isLive ? '' : game.status);

  const content = (
    <div>
      <div className={`flex items-center justify-between ${padding}`}>
        <div className="flex flex-col items-center gap-1">
          <div className={`${textSize} font-bold`}>{game.homeAbbrev}</div>
          {game.homeLogoUrl && (
            <img src={game.homeLogoUrl} alt={game.homeAbbrev} className={size === 'large' ? 'w-16 h-16' : 'w-8 h-8'} />
          )}
        </div>
        <div className="flex flex-col items-center gap-1">
          <div className={`${scoreSize} font-bold`}>
            {game.homeScore}–{game.awayScore}
          </div>
          <div className="text-xs text-neutral-600 flex items-center gap-2">
            {isLive ? (
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 bg-red-500 rounded-full animate-pulse"></span>
                <span>LIVE</span>
                {periodDisplay && <span>• {periodDisplay}</span>}
              </span>
            ) : game.startTime ? (
              <span className="text-neutral-500">Puck Drop: {game.startTime}</span>
            ) : (
              <span>{periodDisplay || game.status}</span>
            )}
          </div>
        </div>
        <div className="flex flex-col items-center gap-1">
          <div className={`${textSize} font-bold`}>{game.awayAbbrev}</div>
          {game.awayLogoUrl && (
            <img src={game.awayLogoUrl} alt={game.awayAbbrev} className={size === 'large' ? 'w-16 h-16' : 'w-8 h-8'} />
          )}
        </div>
      </div>
      
      {/* Expandable goal feed */}
      {isLive && (
        <div className="border-t border-neutral-300">
          <button
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setExpanded(!expanded);
            }}
            className="w-full px-6 py-2 text-xs font-semibold text-neutral-600 hover:bg-neutral-300 transition-colors flex items-center justify-between"
          >
            <span>View More</span>
            <span>{expanded ? '▲' : '▼'}</span>
          </button>
          
          {expanded && (
            <div className="px-6 pb-4 max-h-48 overflow-y-auto">
              {loadingGoals && goals.length === 0 ? (
                <div className="text-xs text-neutral-500 py-2">Loading goals...</div>
              ) : goals.length === 0 ? (
                <div className="text-xs text-neutral-500 py-2">No goals yet</div>
              ) : (
                <div className="space-y-2">
                  {goals.map((goal, idx) => (
                    <div key={idx} className="text-xs border-l-2 border-blue-500 pl-2">
                      <div className="font-semibold">
                        Goal {goal.goalNumber}: {goal.scorer || 'Unknown'} {goal.team && `(${goal.team})`}
                      </div>
                      {goal.assists && goal.assists.length > 0 && (
                        <div className="text-neutral-600">
                          Assists: {goal.assists.join(', ')}
                        </div>
                      )}
                      <div className="text-neutral-500">
                        P{goal.period} {goal.timeRemaining}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );

  if (clickable) {
    return (
      <Link href={`/games/${game.id}`} className={containerClass}>
        {content}
      </Link>
    );
  }

  return <div className={containerClass}>{content}</div>;
}

