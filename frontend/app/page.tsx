'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import GameScoreBanner from '@/components/GameScoreBanner';
import StandingsCard from '@/components/StandingsCard';
import { fetchGames, fetchGamePlayers, fetchStandings, type GameSummary, type PlayerRating, type StandingsRow } from '@/lib/api';

export default function HomePage() {
  const [games, setGames] = useState<GameSummary[]>([]);
  const [bestPlayers, setBestPlayers] = useState<PlayerRating[]>([]);
  const [worstPlayers, setWorstPlayers] = useState<PlayerRating[]>([]);
  const [standings, setStandings] = useState<{ [division: string]: StandingsRow[] }>({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let pollInterval: NodeJS.Timeout | null = null;
    let isMounted = true;

    async function loadData() {
      if (!isMounted) return;
      
      setLoading(true);
      try {
        // Fetch games and standings in parallel
        const [gamesData, standingsData] = await Promise.all([
          fetchGames(),
          fetchStandings()
        ]);
        
        if (!isMounted) return;
        
        setGames(gamesData);
        setStandings(standingsData);

        // Fetch player ratings for all final games in parallel
        const finalGames = gamesData.filter(g => g.status === 'Final' || g.status === 'FINAL');
        if (finalGames.length > 0) {
          // Fetch all player data in parallel instead of sequentially
          const playerPromises = finalGames.slice(0, 3).map(game => 
            fetchGamePlayers(game.id)
          );
          const playerResults = await Promise.all(playerPromises);
          const allPlayers = playerResults.flat();

          // Sort and get best/worst
          const sorted = [...allPlayers].sort((a, b) => b.rating - a.rating);
          setBestPlayers(sorted.slice(0, 3));
          setWorstPlayers(sorted.slice(-3).reverse());
        }
      } catch (error) {
        console.error('Error loading data:', error);
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    }

    // Initial load
    loadData();

    // Set up polling with dynamic interval
    // Start with 60s, will adjust after first load
    pollInterval = setInterval(() => {
      if (isMounted) {
        loadData();
      }
    }, 60000); // Start with 60s, adjust after first data load
    
    // Adjust polling interval after initial data loads
    setTimeout(() => {
      if (isMounted && pollInterval) {
        clearInterval(pollInterval);
        
        // Check current games state
        const currentGames = games;
        const liveGames = currentGames.filter(g => g.isLive || g.status === 'LIVE' || g.status === 'IN PROGRESS');
        const pollIntervalMs = liveGames.length > 0 ? 12000 : 60000;
        
        pollInterval = setInterval(() => {
          if (isMounted) {
            loadData();
          }
        }, pollIntervalMs);
      }
    }, 3000);

    // Cleanup
    return () => {
      isMounted = false;
      if (pollInterval) {
        clearInterval(pollInterval);
      }
    };
  }, []); // Empty deps - only run on mount

  // Map division names to display titles
  const divisionTitles: { [key: string]: string } = {
    'Atlantic': 'ATL',
    'Metropolitan': 'MET',
    'Central': 'CEN',
    'Pacific': 'PAC'
  };

  // Get division standings in order
  const atlantic = standings['Atlantic'] || [];
  const metropolitan = standings['Metropolitan'] || [];
  const central = standings['Central'] || [];
  const pacific = standings['Pacific'] || [];
  
  // Combine for wild card (top 2 non-division winners from each conference)
  const easternWildCard = [...atlantic, ...metropolitan]
    .sort((a, b) => b.points - a.points || a.rank - b.rank)
    .slice(3, 5); // Skip top 3 (division winners + 1st wild card), take next 2
  const westernWildCard = [...central, ...pacific]
    .sort((a, b) => b.points - a.points || a.rank - b.rank)
    .slice(3, 5);

  if (loading) {
    return (
      <div className="min-h-screen bg-neutral-200 flex items-center justify-center">
        <div className="w-full max-w-md px-6">
          <div className="text-center mb-4">
            <div className="text-lg font-medium mb-2">Loading games...</div>
            <div className="text-sm text-neutral-600">Fetching game data and stats</div>
          </div>
          <div className="w-full bg-neutral-300 rounded-full h-2 overflow-hidden">
            <div className="h-full bg-blue-600 rounded-full animate-[shimmer_1.5s_ease-in-out_infinite]" style={{ width: '60%' }}></div>
          </div>
        </div>
      </div>
    );
  }

  if (games.length === 0) {
    return (
      <div className="min-h-screen bg-neutral-200 flex items-center justify-center">
        <div className="text-center px-6">
          <div className="text-2xl font-semibold mb-2">No games found</div>
          <div className="text-neutral-600 mb-4">
            There are no NHL games scheduled for today.
          </div>
          <div className="text-sm text-neutral-500">
            Check back later or try a different date.
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-neutral-200">
      <div className="max-w-[1200px] mx-auto px-6 py-8">
        <div className="grid grid-cols-[260px_minmax(0,1fr)_260px] gap-6">
          {/* Left Column - Standings */}
          <div className="h-full flex flex-col space-y-4">
            {atlantic.length > 0 && <StandingsCard title="ATL" rows={atlantic} />}
            {metropolitan.length > 0 && <StandingsCard title="MET" rows={metropolitan} />}
            {easternWildCard.length > 0 && <StandingsCard title="WC" rows={easternWildCard} />}
          </div>

          {/* Center Column - All Games as Scoreboards */}
          <div className="flex flex-col gap-4">
            {games.map((game) => (
              <div key={game.id} className="rounded-3xl bg-neutral-200 shadow-sm">
                <GameScoreBanner game={game} size="large" clickable={true} />
              </div>
            ))}
          </div>

          {/* Right Column - Summary Panels */}
          <div className="flex flex-col space-y-4">
            {/* Best Players */}
            <div className="rounded-3xl bg-neutral-200 shadow-sm p-4">
              <div className="text-xs font-semibold tracking-wide uppercase mb-3">
                Best Players Tonight
              </div>
              <div className="space-y-2">
                {bestPlayers.length > 0 ? (
                  bestPlayers.map((player) => (
                    <PlayerSummaryRow key={player.id} player={player} />
                  ))
                ) : (
                  <div className="text-xs text-neutral-500">No data available</div>
                )}
              </div>
            </div>

            {/* Worst Players */}
            <div className="rounded-3xl bg-neutral-200 shadow-sm p-4">
              <div className="text-xs font-semibold tracking-wide uppercase mb-3">
                Worst Players Tonight
              </div>
              <div className="space-y-2">
                {worstPlayers.length > 0 ? (
                  worstPlayers.map((player) => (
                    <PlayerSummaryRow key={player.id} player={player} />
                  ))
                ) : (
                  <div className="text-xs text-neutral-500">No data available</div>
                )}
              </div>
            </div>

            {/* Placeholder Panel */}
            <div className="rounded-3xl bg-neutral-200 shadow-sm p-4">
              <div className="text-xs font-semibold tracking-wide uppercase">
                Additional Stats
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function PlayerSummaryRow({ player }: { player: PlayerRating }) {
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
    <div className="flex items-center justify-between text-xs">
      <span className="font-medium">{player.name}</span>
      <span
        className={`px-2 py-1 rounded-full text-white font-bold text-[10px] ${getColorClass(
          player.rating
        )}`}
      >
        {player.rating.toFixed(1)}
      </span>
    </div>
  );
}

