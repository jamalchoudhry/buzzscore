'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams, useSearchParams } from 'next/navigation';
import type { PlayerGameStats } from '@/hotmob/types/PlayerGameStats';
import type { GameMeta } from '@/hotmob/types/GameMeta';

export default function GameDebugPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const gameId = params.gameId as string;
  const [players, setPlayers] = useState<PlayerGameStats[] | null>(null);
  const [meta, setMeta] = useState<GameMeta | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sortBy, setSortBy] = useState(searchParams.get('sort_by') || 'team');
  const [teamFilter, setTeamFilter] = useState(searchParams.get('team_filter') || '');

  useEffect(() => {
    async function loadRawData() {
      setLoading(true);
      setError(null);
      try {
        // Fetch stats and meta from new API routes
        const [statsRes, metaRes] = await Promise.all([
          fetch(`/api/games/${gameId}/stats`),
          fetch(`/api/games/${gameId}/meta`),
        ]);

        if (!statsRes.ok) {
          throw new Error(`Failed to fetch stats: ${statsRes.status} ${statsRes.statusText}`);
        }

        const statsData = (await statsRes.json()) as PlayerGameStats[];
        setPlayers(statsData);

        // Meta is optional, don't fail if it's missing
        if (metaRes.ok) {
          const metaData = (await metaRes.json()) as GameMeta;
          setMeta(metaData);
        }
      } catch (err: any) {
        console.error('[Debug] Error loading raw data:', err);
        setError(err.message || 'Unknown error');
        setPlayers(null);
      } finally {
        setLoading(false);
      }
    }

    if (gameId) {
      loadRawData();
    }
  }, [gameId]);

  if (loading) {
    return (
      <div className="min-h-screen bg-neutral-200 flex items-center justify-center">
        <div className="w-full max-w-md px-6">
          <div className="text-center mb-4">
            <div className="text-lg font-medium mb-2">Loading raw data...</div>
            <div className="text-sm text-neutral-600">Fetching debug information</div>
          </div>
          <div className="w-full bg-neutral-300 rounded-full h-2 overflow-hidden">
            <div className="h-full bg-blue-600 rounded-full animate-[shimmer_1.5s_ease-in-out_infinite]" style={{ width: '60%' }}></div>
          </div>
        </div>
      </div>
    );
  }

  if (error || !players || players.length === 0) {
    return (
      <div className="min-h-screen bg-neutral-200 flex items-center justify-center">
        <div className="text-center">
          <h1 className="text-2xl font-bold mb-4">
            {error ? `Error: ${error}` : 'No data found'}
          </h1>
          <Link href={`/games/${gameId}`} className="text-blue-600 hover:underline">
            ← Back to game
          </Link>
        </div>
      </div>
    );
  }

  // Sort and filter players based on UI controls (computed, not in useEffect)
  let displayPlayers = [...players];
  
  if (teamFilter) {
    displayPlayers = displayPlayers.filter(
      (p) => p.team?.toUpperCase() === teamFilter.toUpperCase()
    );
  }

  // Apply sorting
  if (sortBy === 'team') {
    displayPlayers.sort((a, b) => (a.team || '').localeCompare(b.team || ''));
  } else if (sortBy === 'position') {
    displayPlayers.sort((a, b) => (a.position || '').localeCompare(b.position || ''));
  } else if (sortBy === 'name') {
    displayPlayers.sort((a, b) => a.name.localeCompare(b.name));
  } else if (sortBy === 'rating') {
    displayPlayers.sort((a, b) => (b.rating || 0) - (a.rating || 0));
  }

  return (
    <div className="min-h-screen bg-neutral-200 p-8">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="mb-6">
          <Link
            href={`/games/${gameId}`}
            className="text-[10px] font-semibold uppercase tracking-[0.2em] hover:underline mb-4 inline-block"
          >
            ← Back to game view
          </Link>
          <h1 className="text-2xl font-bold mb-2">Debug Data - Game {gameId}</h1>
          <div className="text-sm text-gray-600 mb-4">
            {meta?.homeTeam || 'HOME'} vs {meta?.awayTeam || 'AWAY'} | {players.length} players
          </div>
        </div>

        {/* Filters */}
        <div className="bg-white rounded-lg p-4 mb-6 shadow-sm">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-semibold mb-2">Sort By</label>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md"
              >
                <option value="team">Team</option>
                <option value="position">Position</option>
                <option value="name">Name</option>
                <option value="rating">Rating</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-semibold mb-2">Filter by Team</label>
              <select
                value={teamFilter}
                onChange={(e) => setTeamFilter(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md"
              >
                <option value="">All Teams</option>
                {meta?.homeTeam && <option value={meta.homeTeam}>{meta.homeTeam}</option>}
                {meta?.awayTeam && <option value={meta.awayTeam}>{meta.awayTeam}</option>}
              </select>
            </div>
          </div>
        </div>

        {/* JSON View */}
        <div className="bg-white rounded-lg shadow-sm overflow-hidden mb-6">
          <div className="p-4 border-b border-gray-200">
            <h2 className="text-lg font-semibold">PlayerGameStats JSON ({displayPlayers.length} players)</h2>
          </div>
          <div className="overflow-x-auto">
            <pre className="p-4 text-xs overflow-auto max-h-[70vh] bg-neutral-50">
              {JSON.stringify(displayPlayers, null, 2)}
            </pre>
          </div>
        </div>

        {/* Summary Table */}
        <div className="bg-white rounded-lg shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Name
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Team
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Position
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Rating
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    TOI
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Goals
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Assists
                  </th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {displayPlayers.map((player) => (
                  <tr key={player.playerId} className="hover:bg-gray-50">
                    <td className="px-4 py-3 whitespace-nowrap text-sm font-medium text-gray-900">
                      {player.name}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-500">
                      {player.team || '-'}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-500">
                      {player.position || '-'}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-500">
                      {player.rating?.toFixed(1) || '-'}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-500">
                      {Math.round(player.icetime?.total || 0)}s
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-500">
                      {player.individual?.goals || 0}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-500">
                      {player.individual?.assists || 0}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

