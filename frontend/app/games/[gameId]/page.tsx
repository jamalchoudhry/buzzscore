'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import TeamBoard from '@/components/TeamBoard';
import StarsColumn from '@/components/StarsColumn';
import PlayerInfoCard from '@/components/PlayerInfoCard';
import { fetchGameEvents, type PlayerRating, type PlayerStats, type GameEvents, type GameEventsFilters } from '@/lib/api';
import EventMap from '@/components/EventMap';
import { useGameStats } from '@/hotmob/hooks/useGameStats';
import { filterByTeam, sortByRating, toPlayerRating, playerGameStatsToPlayerStats, splitPlayersByTeamAndPosition } from '@/hotmob/transform';
import { attachRatings } from '@/hotmob/ratings';

export default function GameDetailPage() {
  const params = useParams();
  const gameId = params.gameId as string;
  
  // Use BuzzScore core hook for game data
  const { stats, meta, loading, error: coreError } = useGameStats(gameId);
  
  // Compute ratings for all players
  const ratedStats = stats ? attachRatings(stats) : [];
  
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedPlayerStats, setSelectedPlayerStats] = useState<PlayerStats | null>(null);
  const [selectedPlayerId, setSelectedPlayerId] = useState<number | null>(null);
  const [events, setEvents] = useState<GameEvents | null>(null);
  const [loadingEvents, setLoadingEvents] = useState(false);
  const [eventFilters, setEventFilters] = useState<GameEventsFilters>({});
  const [activeTab, setActiveTab] = useState<'players' | 'events'>('players');
  const [sortKey, setSortKey] = useState<'team' | 'toi5v5' | 'toitotal' | 'rating' | 'position'>('toi5v5');

  // Polling for live games - simplified version
  useEffect(() => {
    if (!meta?.isLive || !gameId) return;
    
    let pollInterval: NodeJS.Timeout | null = null;
    let isMounted = true;
    
    const pollLiveUpdates = () => {
      if (!isMounted) return;
      setLastUpdated(new Date());
      // The useGameStats hook will refetch on dependency changes
      // We just need to trigger a re-render to update the timestamp
    };
    
    // Poll every 30 seconds for live games
    pollInterval = setInterval(pollLiveUpdates, 30000);
    
    return () => {
      isMounted = false;
      if (pollInterval) {
        clearInterval(pollInterval);
      }
    };
  }, [meta?.isLive, gameId]);
  
  // Update error state from core
  useEffect(() => {
    if (coreError) {
      setError(coreError);
    }
  }, [coreError]);

  // Load events when tab switches to events
  // This hook must be called before any conditional returns
  useEffect(() => {
    const loadEvents = async () => {
      if (activeTab === 'events' && !events && !loadingEvents && gameId) {
        setLoadingEvents(true);
        try {
          const eventsData = await fetchGameEvents(gameId, eventFilters);
          setEvents(eventsData);
        } catch (error) {
          console.error('Error loading events:', error);
          setError('Failed to load event map data');
        } finally {
          setLoadingEvents(false);
        }
      }
    };
    
    loadEvents();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab, gameId]);

  if (loading) {
    return (
      <div className="min-h-screen bg-neutral-200 flex items-center justify-center">
        <div className="w-full max-w-md px-6">
          <div className="text-center mb-4">
            <div className="text-lg font-medium mb-2">Loading game data...</div>
            <div className="text-sm text-neutral-600">Fetching player stats</div>
          </div>
          <div className="w-full bg-neutral-300 rounded-full h-2 overflow-hidden">
            <div className="h-full bg-blue-600 rounded-full animate-[shimmer_1.5s_ease-in-out_infinite]" style={{ width: '60%' }}></div>
          </div>
        </div>
      </div>
    );
  }

  if (!meta) {
    return (
      <div className="min-h-screen bg-neutral-200 flex items-center justify-center">
        <div className="text-center">
          <h1 className="text-2xl font-bold mb-4">Game not found</h1>
          <Link
            href="/"
            className="text-blue-600 hover:underline"
          >
            ← Back to games
          </Link>
        </div>
      </div>
    );
  }

  const handlePlayerClick = (player: PlayerRating) => {
    // Find the corresponding rated player stats
    if (!ratedStats || ratedStats.length === 0) {
      console.warn('No stats available');
      return;
    }
    
    const playerStats = ratedStats.find(p => p.playerId === player.id);
    if (!playerStats) {
      console.warn(`Player stats not found for player ${player.id}`);
      return;
    }
    
    // Convert PlayerGameStats to PlayerStats format for PlayerInfoCard
    const convertedStats = playerGameStatsToPlayerStats(playerStats);
    setSelectedPlayerStats(convertedStats);

    // Update selected player for event map filtering (use NHL numeric playerId when available)
    setSelectedPlayerId(player.playerId ?? null);
  };

  const loadEvents = async () => {
    if (!gameId) return;
    setLoadingEvents(true);
    try {
      const eventsData = await fetchGameEvents(gameId, eventFilters);
      setEvents(eventsData);
    } catch (error) {
      console.error('Error loading events:', error);
      setError('Failed to load event map data');
    } finally {
      setLoadingEvents(false);
    }
  };

  // Sort players based on selected sort key
  // Default: sort by 5v5 TOI descending, then by team
  const sortedRatedStats = [...(ratedStats || [])].sort((a, b) => {
    if (sortKey === 'toi5v5') {
      // Sort by 5v5 TOI (EV icetime) descending
      const a5v5 = a.icetime.ev ?? 0;
      const b5v5 = b.icetime.ev ?? 0;
      if (b5v5 !== a5v5) return b5v5 - a5v5;
      // Tie-breaker: team, then name
      return a.team.localeCompare(b.team) || a.name.localeCompare(b.name);
    }
    
    if (sortKey === 'toitotal') {
      // Sort by total TOI descending
      const aTotal = a.icetime.total ?? 0;
      const bTotal = b.icetime.total ?? 0;
      if (bTotal !== aTotal) return bTotal - aTotal;
      return a.team.localeCompare(b.team) || a.name.localeCompare(b.name);
    }
    
    if (sortKey === 'rating') {
      // Sort by rating descending
      const aRating = a.rating ?? 0;
      const bRating = b.rating ?? 0;
      if (bRating !== aRating) return bRating - aRating;
      return a.team.localeCompare(b.team) || a.name.localeCompare(b.name);
    }
    
    if (sortKey === 'position') {
      // Sort by position (D first, then F, then G), then by TOI
      const positionOrder: Record<string, number> = { D: 0, C: 1, LW: 1, RW: 1, F: 1, G: 2 };
      const aPos = positionOrder[a.position] ?? 99;
      const bPos = positionOrder[b.position] ?? 99;
      if (aPos !== bPos) return aPos - bPos;
      // Within same position group, sort by TOI
      const aTotal = a.icetime.total ?? 0;
      const bTotal = b.icetime.total ?? 0;
      if (bTotal !== aTotal) return bTotal - aTotal;
      return a.team.localeCompare(b.team) || a.name.localeCompare(b.name);
    }
    
    // Default: team, then name
    return a.team.localeCompare(b.team) || a.name.localeCompare(b.name);
  });

  // Split players by team and position using the helper function
  // This ensures players are properly organized by team (home/away) and position (forwards/defence/goalies)
  const homeTeamCode = meta?.homeTeam || '';
  const awayTeamCode = meta?.awayTeam || '';
  
  const homeBuckets = splitPlayersByTeamAndPosition(sortedRatedStats, homeTeamCode);
  const awayBuckets = splitPlayersByTeamAndPosition(sortedRatedStats, awayTeamCode);
  
  // Convert to PlayerRating format for TeamBoard component
  // Combine forwards, defence, and goalies for each team
  const homeTeam: PlayerRating[] = [
    ...homeBuckets.forwards.map(toPlayerRating),
    ...homeBuckets.defence.map(toPlayerRating),
    ...homeBuckets.goalies.map(toPlayerRating),
  ];
  
  const awayTeam: PlayerRating[] = [
    ...awayBuckets.forwards.map(toPlayerRating),
    ...awayBuckets.defence.map(toPlayerRating),
    ...awayBuckets.goalies.map(toPlayerRating),
  ];
  
  // Determine display team names (use meta if available, otherwise show placeholders)
  const displayHomeTeam = meta?.homeTeam && meta.homeTeam !== 'HOME' ? meta.homeTeam : 'HOME';
  const displayAwayTeam = meta?.awayTeam && meta.awayTeam !== 'AWAY' ? meta.awayTeam : 'AWAY';

  // Debug: log ratings computation and team filtering
  if (ratedStats.length > 0) {
    const sample = ratedStats[0];
    const converted = toPlayerRating(sample);
    const goalies = ratedStats.filter(p => p.position === 'G' || p.position === '65');
    console.log('[Ratings] Computed ratings for', ratedStats.length, 'players');
    console.log('[Ratings] Goalies found:', goalies.length, goalies.map(g => g.name));
    console.log('[Ratings] Sample player:', sample.name, 'team:', sample.team, 'position:', sample.position);
    console.log('[Ratings] Sample converted position:', converted.position);
    console.log('[Ratings] Meta teams:', { home: meta?.homeTeam, away: meta?.awayTeam });
    console.log('[Ratings] Overall (0-1):', sample.ratings?.overall);
    console.log('[Ratings] Scaled (0-10):', sample.ratings?.overall * 10);
    console.log('[Ratings] Final rating passed to card:', converted.rating);
    console.log('[Ratings] Teams split:', { 
      home: { total: homeTeam.length, forwards: homeBuckets.forwards.length, defence: homeBuckets.defence.length, goalies: homeBuckets.goalies.length },
      away: { total: awayTeam.length, forwards: awayBuckets.forwards.length, defence: awayBuckets.defence.length, goalies: awayBuckets.goalies.length }
    });
    console.log('[Ratings] Display team names:', { home: displayHomeTeam, away: displayAwayTeam });
  }

  // Three stars (top 3 rated players from the game)
  const sortedPlayers = ratedStats ? sortByRating(ratedStats) : [];
  const topThree = sortedPlayers
    .slice(0, 3)
    .map((player, index) => ({
      rank: (index + 1) as 1 | 2 | 3,
      playerName: player.name,
      teamAbbrev: player.team,
    }));

  return (
    <div className="min-h-screen bg-neutral-200">
      <div className="max-w-6xl mx-auto px-4 py-8">
        {/* Top bar */}
        <div className="flex items-center justify-between mb-6">
          <Link
            href="/"
            className="text-[10px] font-semibold uppercase tracking-[0.2em] hover:underline"
          >
            ← All games
          </Link>

          <div className="text-center">
            <div className="text-[10px] uppercase tracking-[0.25em] mb-1">
              NHL Game
              {meta?.isLive && (
                <span className="ml-2 flex items-center gap-1 text-red-500">
                  <span className="w-2 h-2 bg-red-500 rounded-full animate-pulse"></span>
                  LIVE
                </span>
              )}
            </div>
            <div className="flex items-baseline gap-4 justify-center text-sm font-semibold uppercase">
              <span>{meta?.homeTeam}</span>
              <span className="text-3xl font-bold">{meta?.homeScore ?? 0}–{meta?.awayScore ?? 0}</span>
              <span>{meta?.awayTeam}</span>
            </div>
            {(meta?.period || meta?.timeRemaining) && (
              <div className="text-xs text-neutral-600 mt-1">
                {meta?.period && `Period ${meta.period}`}
                {meta?.timeRemaining && ` - ${meta.timeRemaining}`}
              </div>
            )}
            {lastUpdated && meta?.isLive && (
              <div className="text-[10px] text-neutral-500 mt-1">
                Last updated: {lastUpdated.toLocaleTimeString()}
              </div>
            )}
            {error && (
              <div className="text-[10px] text-red-500 mt-1">
                {error}
              </div>
            )}
          </div>

          <div className="w-20 flex justify-end">
            <Link
              href={`/games/${gameId}/debug`}
              className="text-[10px] font-semibold uppercase tracking-[0.2em] hover:underline text-blue-600"
            >
              Debug Data →
            </Link>
          </div>
        </div>

        {/* Tabs */}
        <div className="mb-6 border-b border-neutral-300">
          <div className="flex gap-4 items-center justify-between">
            <div className="flex gap-4">
              <button
                onClick={() => setActiveTab('players')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === 'players'
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-neutral-600 hover:text-neutral-800'
                }`}
              >
                Player Ratings
              </button>
              <button
                onClick={() => setActiveTab('events')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === 'events'
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-neutral-600 hover:text-neutral-800'
                }`}
              >
                Event Map
              </button>
            </div>
            
            {/* Sort Controls (only show on players tab) */}
            {activeTab === 'players' && (
              <div className="flex items-center gap-2">
                <label className="text-xs font-semibold uppercase tracking-wide text-neutral-600">
                  Sort by:
                </label>
                <select
                  value={sortKey}
                  onChange={(e) => setSortKey(e.target.value as typeof sortKey)}
                  className="px-3 py-1 text-sm border border-neutral-300 rounded bg-white"
                >
                  <option value="toi5v5">5v5 TOI</option>
                  <option value="toitotal">Total TOI</option>
                  <option value="rating">Rating</option>
                  <option value="position">Position</option>
                  <option value="team">Team</option>
                </select>
              </div>
            )}
          </div>
        </div>

        {/* Tab Content */}
        {activeTab === 'players' && (
          <div className="grid grid-cols-[1fr_auto_1fr] gap-10 items-start">
            <TeamBoard teamName={displayAwayTeam} players={awayTeam} onPlayerClick={handlePlayerClick} />
            <StarsColumn stars={topThree} />
            <TeamBoard teamName={displayHomeTeam} players={homeTeam} align="right" onPlayerClick={handlePlayerClick} />
          </div>
        )}

        {activeTab === 'events' && (
          <div className="bg-white rounded-lg p-6 shadow-sm">
            {loadingEvents ? (
              <div className="text-center py-12">
                <div className="text-lg font-medium mb-2">Loading event map...</div>
                <div className="text-sm text-neutral-600">Fetching game events</div>
              </div>
            ) : events ? (
              <div>
                {/* Filters */}
                <div className="mb-6 flex flex-wrap gap-4 items-center">
                  <div>
                    <label className="text-sm font-medium text-neutral-700 mr-2">Event Type:</label>
                    <select
                      value={eventFilters.type || ''}
                      onChange={async (e) => {
                        const newFilters = { ...eventFilters, type: e.target.value || undefined };
                        setEventFilters(newFilters);
                        setLoadingEvents(true);
                        try {
                          const eventsData = await fetchGameEvents(gameId, newFilters);
                          setEvents(eventsData);
                        } catch (error) {
                          console.error('Error loading events:', error);
                          setError('Failed to load event map data');
                        } finally {
                          setLoadingEvents(false);
                        }
                      }}
                      className="px-3 py-1 border border-neutral-300 rounded text-sm"
                    >
                      <option value="">All</option>
                      <option value="goal">Goals</option>
                      <option value="shot">Shots</option>
                      <option value="shot-on-goal">Shots on Goal</option>
                      <option value="hit">Hits</option>
                      <option value="penalty">Penalties</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-sm font-medium text-neutral-700 mr-2">Period:</label>
                    <select
                      value={eventFilters.period || ''}
                      onChange={async (e) => {
                        const newFilters = { ...eventFilters, period: e.target.value ? parseInt(e.target.value) : undefined };
                        setEventFilters(newFilters);
                        setLoadingEvents(true);
                        try {
                          const eventsData = await fetchGameEvents(gameId, newFilters);
                          setEvents(eventsData);
                        } catch (error) {
                          console.error('Error loading events:', error);
                          setError('Failed to load event map data');
                        } finally {
                          setLoadingEvents(false);
                        }
                      }}
                      className="px-3 py-1 border border-neutral-300 rounded text-sm"
                    >
                      <option value="">All</option>
                      <option value="1">Period 1</option>
                      <option value="2">Period 2</option>
                      <option value="3">Period 3</option>
                      <option value="4">Overtime</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-sm font-medium text-neutral-700 mr-2">Team:</label>
                    <select
                      value={eventFilters.team || ''}
                      onChange={async (e) => {
                        const newFilters = { ...eventFilters, team: e.target.value || undefined };
                        setEventFilters(newFilters);
                        setLoadingEvents(true);
                        try {
                          const eventsData = await fetchGameEvents(gameId, newFilters);
                          setEvents(eventsData);
                        } catch (error) {
                          console.error('Error loading events:', error);
                          setError('Failed to load event map data');
                        } finally {
                          setLoadingEvents(false);
                        }
                      }}
                      className="px-3 py-1 border border-neutral-300 rounded text-sm"
                    >
                      <option value="">All</option>
                      {meta?.homeTeam && <option value={meta.homeTeam}>{meta.homeTeam}</option>}
                      {meta?.awayTeam && <option value={meta.awayTeam}>{meta.awayTeam}</option>}
                    </select>
                  </div>
                </div>

                {/* Event Map */}
                <EventMap events={events.events} selectedPlayerId={selectedPlayerId ?? null} />
              </div>
            ) : (
              <div className="text-center py-12">
                <div className="text-lg font-medium mb-2">No event data available</div>
                <div className="text-sm text-neutral-600">Event coordinates may not be available for this game</div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Player Info Card Modal */}
      {selectedPlayerStats && (
        <PlayerInfoCard 
          stats={selectedPlayerStats} 
          onClose={() => setSelectedPlayerStats(null)} 
        />
      )}
      
    </div>
  );
}
