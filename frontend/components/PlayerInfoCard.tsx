'use client';

import { PlayerStats } from '@/types';

import type { UiStrengthStats } from '@/hotmob/transform/playerGameStatsToPlayerStats';

interface PlayerInfoCardProps {
  stats: (PlayerStats & { headshotUrl?: string; strengthStats?: UiStrengthStats; goalie?: any; kind?: 'skater' | 'goalie'; rating?: number }) | null;
  onClose: () => void;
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

export default function PlayerInfoCard({ stats, onClose }: PlayerInfoCardProps) {
  if (!stats) return null;

  const formatStat = (value: number | string | undefined | null): string => {
    if (value === null || value === undefined) return '—';
    if (typeof value === 'number') {
      if (value % 1 === 0) return value.toString();
      return value.toFixed(2);
    }
    return String(value);
  };

  const ratingColorClass = getRatingColorClass(stats.rating);

  const nhlStats = stats.nhlApi || {};
  const nstStats = stats.nst || {};
  const mpStats = stats.moneypuck || {};

  // Goalie-specific layout: no NST CF/xGF table, show saves/shots instead.
  if (stats.kind === 'goalie' && stats.goalie) {
    const g = stats.goalie;
    const formatPct = (value: number | null | undefined): string =>
      value === null || value === undefined ? '—' : `${value.toFixed(1)}%`;

    // Determine whether we actually have any MoneyPuck goalie metrics.
    // If all the key fields are null/undefined, show a clear message instead of a
    // column full of em-dashes so users know it's a data availability issue.
    const hasMoneypuckGoalieData =
      g.xGoalsAgainst != null ||
      g.goalsSavedAboveExpected != null ||
      g.highDangerShotAttempts != null ||
      g.highDangerGoalsAgainst != null ||
      g.savePctUnblocked != null ||
      g.reboundShotsAgainst != null ||
      g.reboundGoalsAgainst != null;

    return (
      <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50" onClick={onClose}>
        <div
          className="bg-white rounded-lg p-8 max-w-3xl w-full mx-4 max-h-[90vh] overflow-y-auto"
          onClick={(e) => e.stopPropagation()}
        >
          {/* Header */}
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-4">
              {stats.headshotUrl ? (
                <div className="relative inline-block flex-shrink-0">
                  {/* Circle container with overflow-hidden for clean circular crop */}
                  <div className="h-24 w-24 rounded-full bg-black overflow-hidden">
                    <img 
                      src={stats.headshotUrl} 
                      alt={stats.playerName}
                      className="w-full h-full object-cover"
                      onError={(e) => {
                        e.currentTarget.style.display = 'none';
                        const parent = e.currentTarget.parentElement;
                        if (parent) {
                          parent.className = 'h-24 w-24 rounded-full bg-black overflow-hidden';
                        }
                      }}
                    />
                  </div>
                  {/* Rating badge positioned outside the circle, overlapping the edge */}
                  {stats.rating !== undefined && stats.rating > 0 && (
                    <div
                      className={`
                        absolute top-0 right-0 z-10
                        rounded-full px-2.5 py-1.5 min-w-[36px] text-center
                        text-sm font-bold text-white leading-none
                        shadow-lg border-2 border-white
                        ${ratingColorClass}
                      `}
                      style={{
                        transform: 'translate(25%, -25%)'
                      }}
                    >
                      {stats.rating.toFixed(1)}
                    </div>
                  )}
                </div>
              ) : (
                <div className="h-24 w-24 rounded-full bg-black flex-shrink-0" />
              )}
              <div>
                <h2 className="text-2xl font-bold uppercase tracking-wide">{stats.playerName}</h2>
                <p className="text-sm text-gray-600 uppercase">{stats.teamAbbrev} • G</p>
              </div>
            </div>
            <button
              onClick={onClose}
              className="text-gray-500 hover:text-gray-700 text-2xl font-bold"
            >
              ×
            </button>
          </div>

          <div className="grid grid-cols-2 gap-8">
            {/* NHL Goalie Block */}
            <div>
              <h3 className="text-sm font-bold uppercase tracking-wide mb-4">From NHL API:</h3>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-600">Saves:</span>
                  <span className="font-semibold">{formatStat(g.saves)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-600">Shots Against:</span>
                  <span className="font-semibold">{formatStat(g.shotsAgainst)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-600">Save %:</span>
                  <span className="font-semibold">{formatPct(g.savePct)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-600">Goals Against:</span>
                  <span className="font-semibold">{formatStat(g.goalsAgainst)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-600">Decision:</span>
                  <span className="font-semibold">{g.decision ?? '—'}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-600">TOI:</span>
                  <span className="font-semibold">{formatStat(nhlStats.toi)}</span>
                </div>

                <div className="mt-4 text-xs font-semibold text-gray-700 uppercase">Shots / Saves by Strength</div>
                <div className="space-y-1 text-xs">
                  <div className="flex justify-between">
                    <span className="text-gray-600">EV:</span>
                    <span className="font-semibold">
                      {formatStat(g.evSaves)}/{formatStat(g.evShotsAgainst)} SV/SA
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">PP:</span>
                    <span className="font-semibold">
                      {formatStat(g.ppSaves)}/{formatStat(g.ppShotsAgainst)} SV/SA
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">PK:</span>
                    <span className="font-semibold">
                      {formatStat(g.pkSaves)}/{formatStat(g.pkShotsAgainst)} SV/SA
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* MoneyPuck Goalie Block */}
            <div>
              <h3 className="text-sm font-bold uppercase tracking-wide mb-4">From MP:</h3>
              {hasMoneypuckGoalieData ? (
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-gray-600">xGA:</span>
                    <span className="font-semibold">{formatStat(g.xGoalsAgainst)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">GSAx:</span>
                    <span className="font-semibold">{formatStat(g.goalsSavedAboveExpected)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">HD Shots/Goals:</span>
                    <span className="font-semibold">
                      {g.highDangerShotAttempts != null
                        ? `${formatStat(g.highDangerShotAttempts)}/${formatStat(g.highDangerGoalsAgainst ?? 0)}`
                        : '—'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">Save % (Unblocked):</span>
                    <span className="font-semibold">{formatPct(g.savePctUnblocked ?? null)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">Rebound Shots/Goals:</span>
                    <span className="font-semibold">
                      {g.reboundShotsAgainst != null
                        ? `${formatStat(g.reboundShotsAgainst)}/${formatStat(g.reboundGoalsAgainst ?? 0)}`
                        : '—'}
                    </span>
                  </div>
                </div>
              ) : (
                <div className="text-sm text-gray-600">
                  No MoneyPuck data available for this game.
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50" onClick={onClose}>
      <div 
        className="bg-white rounded-lg p-8 max-w-4xl w-full mx-4 max-h-[90vh] overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-4">
            {stats.headshotUrl ? (
              <div className="relative inline-block flex-shrink-0">
                {/* Circle container with overflow-hidden for clean circular crop */}
                <div className="h-24 w-24 rounded-full bg-black overflow-hidden">
                  <img 
                    src={stats.headshotUrl} 
                    alt={stats.playerName}
                    className="w-full h-full object-cover"
                    onError={(e) => {
                      e.currentTarget.style.display = 'none';
                      const parent = e.currentTarget.parentElement;
                      if (parent) {
                        parent.className = 'h-24 w-24 rounded-full bg-black overflow-hidden';
                      }
                    }}
                  />
                </div>
                {/* Rating badge positioned outside the circle, overlapping the edge */}
                {stats.rating !== undefined && stats.rating > 0 && (
                  <div
                    className={`
                      absolute top-0 right-0 z-10
                      rounded-full px-2.5 py-1.5 min-w-[36px] text-center
                      text-sm font-bold text-white leading-none
                      shadow-lg border-2 border-white
                      ${ratingColorClass}
                    `}
                    style={{
                      transform: 'translate(25%, -25%)'
                    }}
                  >
                    {stats.rating.toFixed(1)}
                  </div>
                )}
              </div>
            ) : (
              <div className="h-24 w-24 rounded-full bg-black flex-shrink-0" />
            )}
            <div>
              <h2 className="text-2xl font-bold uppercase tracking-wide">{stats.playerName}</h2>
              <p className="text-sm text-gray-600 uppercase">{stats.teamAbbrev} • {stats.position}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-gray-500 hover:text-gray-700 text-2xl font-bold"
          >
            ×
          </button>
        </div>

        {/* Three Column Layout (Skaters) */}
        <div className="grid grid-cols-3 gap-8">
          {/* NHL API Column */}
          <div>
            <h3 className="text-sm font-bold uppercase tracking-wide mb-4">From NHL API:</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">Goals:</span>
                <span className="font-semibold">{formatStat(nhlStats.goals)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Assists:</span>
                <span className="font-semibold">{formatStat(nhlStats.assists)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Points:</span>
                <span className="font-semibold">{formatStat(nhlStats.points)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Plus/Minus:</span>
                <span className="font-semibold">{formatStat(nhlStats.plusMinus)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Shots:</span>
                <span className="font-semibold">{formatStat(nhlStats.shots)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">TOI:</span>
                <span className="font-semibold">{formatStat(nhlStats.toi)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">PIM:</span>
                <span className="font-semibold">{formatStat(nhlStats.pim)}</span>
              </div>
              {nhlStats.faceoffWins !== undefined && (
                <div className="flex justify-between">
                  <span className="text-gray-600">Faceoffs:</span>
                  <span className="font-semibold">{formatStat(nhlStats.faceoffWins)}/{formatStat(nhlStats.faceoffLosses)}</span>
                </div>
              )}
              <div className="flex justify-between">
                <span className="text-gray-600">Blocked Shots:</span>
                <span className="font-semibold">{formatStat(nhlStats.blockedShots)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Hits:</span>
                <span className="font-semibold">{formatStat(nhlStats.hits)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Takeaways:</span>
                <span className="font-semibold">{formatStat(nhlStats.takeaways)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Giveaways:</span>
                <span className="font-semibold">{formatStat(nhlStats.giveaways)}</span>
              </div>
            </div>
          </div>

          {/* NST Column */}
          <div>
            <h3 className="text-sm font-bold uppercase tracking-wide mb-4">From NST:</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">TOI (Total):</span>
                <span className="font-semibold">{formatStat(nstStats.toi)}</span>
              </div>
              {nstStats.toiEv !== undefined && (
                <div className="flex justify-between pl-4 text-xs text-gray-500">
                  <span>EV:</span>
                  <span>{formatStat(nstStats.toiEv)}</span>
                </div>
              )}
              {nstStats.toiPp !== undefined && (
                <div className="flex justify-between pl-4 text-xs text-gray-500">
                  <span>PP:</span>
                  <span>{formatStat(nstStats.toiPp)}</span>
                </div>
              )}
              {nstStats.toiPk !== undefined && (
                <div className="flex justify-between pl-4 text-xs text-gray-500">
                  <span>PK:</span>
                  <span>{formatStat(nstStats.toiPk)}</span>
                </div>
              )}
              <div className="flex justify-between">
                <span className="text-gray-600">CF%:</span>
                <span className="font-semibold">{formatStat(nstStats.cfPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">FF%:</span>
                <span className="font-semibold">{formatStat(nstStats.ffPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">SF%:</span>
                <span className="font-semibold">{formatStat(nstStats.sfPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">SF:</span>
                <span className="font-semibold">{formatStat(nstStats.sf)}/{formatStat(nstStats.sa)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">GF%:</span>
                <span className="font-semibold">{formatStat(nstStats.gfPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">xGF%:</span>
                <span className="font-semibold">{formatStat(nstStats.xgfPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">SCF%:</span>
                <span className="font-semibold">{formatStat(nstStats.scfPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">HDCF%:</span>
                <span className="font-semibold">{formatStat(nstStats.hdcfPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">PDO:</span>
                <span className="font-semibold">{formatStat(nstStats.pdo)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">CF:</span>
                <span className="font-semibold">{formatStat(nstStats.cf)}/{formatStat(nstStats.ca)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">xGF:</span>
                <span className="font-semibold">{formatStat(nstStats.xgf)}/{formatStat(nstStats.xga)}</span>
              </div>
            </div>
          </div>

          {/* Moneypuck Column */}
          <div>
            <h3 className="text-sm font-bold uppercase tracking-wide mb-4">From MP:</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">xG:</span>
                <span className="font-semibold">{formatStat(mpStats.xg)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">xGF%:</span>
                <span className="font-semibold">{formatStat(mpStats.xgfPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">CF%:</span>
                <span className="font-semibold">{formatStat(mpStats.corsiForPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">FF%:</span>
                <span className="font-semibold">{formatStat(mpStats.fenwickForPercent)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">PDO:</span>
                <span className="font-semibold">{formatStat(mpStats.pdo)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Individual xG:</span>
                <span className="font-semibold">{formatStat(mpStats.individualXg)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Shot Quality:</span>
                <span className="font-semibold">{formatStat(mpStats.shotQuality)}</span>
              </div>
            </div>
          </div>
        </div>

        {/* Per-Strength Stats Section */}
        {stats.strengthStats && (stats.strengthStats.all || stats.strengthStats.ev5v5 || stats.strengthStats.pp || stats.strengthStats.pk) && (
          <div className="mt-8 border-t border-neutral-200 pt-6">
            <h3 className="text-sm font-bold uppercase tracking-wide mb-4">Stats by Strength Situation</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-neutral-200">
                    <th className="text-left py-2 pr-4 font-semibold text-gray-700">Situation</th>
                    <th className="text-right py-2 px-2 font-semibold text-gray-700">TOI</th>
                    <th className="text-right py-2 px-2 font-semibold text-gray-700">CF%</th>
                    <th className="text-right py-2 px-2 font-semibold text-gray-700">xGF%</th>
                    <th className="text-right py-2 px-2 font-semibold text-gray-700">SF%</th>
                    <th className="text-right py-2 px-2 font-semibold text-gray-700">SF/SA</th>
                    <th className="text-right py-2 px-2 font-semibold text-gray-700">GF-GA</th>
                    <th className="text-right py-2 px-2 font-semibold text-gray-700">CF</th>
                    <th className="text-right py-2 px-2 font-semibold text-gray-700">xGF</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    { label: 'All Situations', stats: stats.strengthStats?.all },
                    { label: '5v5', stats: stats.strengthStats?.ev5v5 },
                    { label: 'PP', stats: stats.strengthStats?.pp },
                    { label: 'PK', stats: stats.strengthStats?.pk },
                  ].map(({ label, stats: sitStats }) => {
                    // Format TOI for display
                    const formatToi = (minutes: number | undefined): string => {
                      if (minutes === undefined || minutes === null || minutes === 0) return '—';
                      const totalSeconds = Math.round(minutes * 60);
                      const mins = Math.floor(totalSeconds / 60);
                      const secs = totalSeconds % 60;
                      return `${mins}:${secs.toString().padStart(2, '0')}`;
                    };

                    return (
                      <tr key={label} className="border-b border-neutral-100">
                        <td className="py-2 pr-4 font-medium">{label}</td>
                        <td className="text-right py-2 px-2">
                          {formatToi((sitStats as any)?.toi)}
                        </td>
                        <td className="text-right py-2 px-2">
                          {sitStats?.cfPercent !== undefined ? `${sitStats.cfPercent.toFixed(1)}%` : '—%'}
                        </td>
                        <td className="text-right py-2 px-2">
                          {sitStats?.xgfPercent !== undefined ? `${sitStats.xgfPercent.toFixed(1)}%` : '—%'}
                        </td>
                        <td className="text-right py-2 px-2">
                          {sitStats?.sfPercent !== undefined ? `${sitStats.sfPercent.toFixed(1)}%` : '—%'}
                        </td>
                        <td className="text-right py-2 px-2 text-gray-600">
                          {sitStats?.sf !== undefined && sitStats?.sa !== undefined
                            ? `${formatStat(sitStats.sf)}/${formatStat(sitStats.sa)}`
                            : '—'}
                        </td>
                        <td className="text-right py-2 px-2">
                          {sitStats?.gf !== undefined && sitStats?.ga !== undefined
                            ? `${formatStat(sitStats.gf)}-${formatStat(sitStats.ga)}`
                            : '—'}
                        </td>
                        <td className="text-right py-2 px-2 text-gray-600">
                          {sitStats?.cf !== undefined && sitStats?.ca !== undefined
                            ? `${formatStat(sitStats.cf)}/${formatStat(sitStats.ca)}`
                            : '—'}
                        </td>
                        <td className="text-right py-2 px-2 text-gray-600">
                          {sitStats?.xgf !== undefined && sitStats?.xga !== undefined
                            ? `${formatStat(sitStats.xgf)}/${formatStat(sitStats.xga)}`
                            : '—'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Debug Section (dev only) */}
        {process.env.NEXT_PUBLIC_BUZZSCORE_DEBUG === '1' && (
          <div className="mt-6 border-t border-neutral-200 pt-4">
            <h3 className="text-xs font-bold uppercase tracking-wide mb-2 text-neutral-500">Debug Info</h3>
            <div className="grid grid-cols-2 gap-2 text-[10px] text-neutral-500">
              <div>NHL ID: {stats.playerId || '—'}</div>
              <div>NST ID: {stats.nst?.toi ? 'Present' : '—'}</div>
              <div>MP ID: {stats.moneypuck?.xg !== undefined ? 'Present' : '—'}</div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

