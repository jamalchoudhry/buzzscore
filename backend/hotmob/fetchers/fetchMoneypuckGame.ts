import type { RawMoneypuckRow } from '../types/RawMoneypuckRow';

/**
 * Fetches raw game data from MoneyPuck API.
 * 
 * Endpoint: https://moneypuck.com/moneypuck/playerData/gameJson/{gameId}.json
 * 
 * MoneyPuck uses the same 10-digit NHL game ID format (e.g., "2025020349").
 * 
 * @param gameId - Full NHL game ID (e.g., "2025020349")
 * @returns Array of RawMoneypuckRow objects, or null if MoneyPuck JSON is not available
 */
export async function fetchMoneypuckGame(gameId: string): Promise<RawMoneypuckRow[] | null> {
  const trimmedId = String(gameId).trim();
  if (!trimmedId) {
    console.warn(`[fetchMoneypuckGame] Empty gameId provided`);
    return null;
  }

  const url = `https://moneypuck.com/moneypuck/playerData/gameJson/${trimmedId}.json`;

  try {
    const res = await fetch(url, {
      // MoneyPuck expects a browser-like client. Some deployments will return
      // 404/empty unless a reasonable User-Agent / Referer are provided.
      headers: {
        // Accept JSON responses
        Accept: 'application/json, text/javascript, */*;q=0.01',
        // Pretend to be a regular browser
        'User-Agent':
          'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
        // Set a referer that matches the public game page, e.g.
        // https://moneypuck.com/g.htm?id=2025020405
        Referer: `https://moneypuck.com/g.htm?id=${trimmedId}`,
        'X-Requested-With': 'XMLHttpRequest',
      },
    });

    if (!res.ok) {
      if (res.status === 404) {
        console.info(
          `[fetchMoneypuckGame] MoneyPuck JSON 404 for game ${gameId} at ${url}. Treating as no MP data.`
        );
      } else {
        console.error(
          `[fetchMoneypuckGame] MoneyPuck API error for gameId=${gameId}: ${res.status} ${res.statusText}`
        );
      }
      // In all non-OK cases, treat as "no MP data" for this game.
      return null;
    }

    const json = await res.json();

    // MoneyPuck API returns an array of player objects
    if (!Array.isArray(json)) {
      console.warn(
        `[fetchMoneypuckGame] Unexpected response structure for gameId=${gameId}: expected array, got ${typeof json}`
      );
      return [];
    }

    // Parse raw rows - coerce to RawMoneypuckRow structure
    const rows: RawMoneypuckRow[] = json.map((player: any) => {
      // MoneyPuck API structure varies - normalize field names
      const raw: RawMoneypuckRow = {
        playerId: player.playerId ?? player.id,
        name: player.playerName ?? player.name ?? player.player ?? '',
        team: player.team ?? player.teamAbbrev ?? '',
        xGoals: player.xGoals ?? player.xg ?? player.ixG ?? player.individualXGoals ?? undefined,
        xg: player.xg ?? player.xGoals ?? player.ixG ?? player.individualXGoals ?? undefined,
        shotQuality: player.shotQuality ?? player.avgShotDistance ?? undefined,
        shots: player.shots ?? player.shotsOnGoal ?? player.iSF ?? undefined,
        onIce_xGoals: player.onIce_xGoals ?? player.xGoalsFor ?? player.xGF ?? undefined,
        onIce_xGoalsAgainst:
          player.onIce_xGoalsAgainst ?? player.xGoalsAgainst ?? player.xGA ?? undefined,
        xGoalsFor: player.xGoalsFor ?? player.onIce_xGoals ?? player.xGF ?? undefined,
        xGoalsAgainst: player.xGoalsAgainst ?? player.onIce_xGoalsAgainst ?? player.xGA ?? undefined,
        fenwick: player.fenwick ?? player.fenwickFor ?? player.ff ?? undefined,
        scoringChances: player.scoringChances ?? player.scf ?? player.scoringChancesFor ?? undefined,
        highDangerChances:
          player.highDangerChances ?? player.hdcf ?? player.highDangerChancesFor ?? undefined,
        hdcf: player.hdcf ?? player.highDangerChances ?? player.highDangerChancesFor ?? undefined,
        scf: player.scf ?? player.scoringChances ?? player.scoringChancesFor ?? undefined,
        goalsFor: player.goalsFor ?? player.gf ?? undefined,
        goalsAgainst: player.goalsAgainst ?? player.ga ?? undefined,
        goals: player.goals ?? player.g ?? undefined,
        assists: player.assists ?? player.a ?? undefined,
        points: player.points ?? player.p ?? undefined,
      };

      return raw;
    });

    console.log(
      `[fetchMoneypuckGame] Successfully fetched ${rows.length} MoneyPuck rows for gameId=${gameId}`
    );

    return rows;
  } catch (err: any) {
    // Handle network errors more gracefully
    const errorMessage = err?.message || String(err);
    if (errorMessage.includes('fetch failed') || errorMessage.includes('ECONNREFUSED')) {
      console.warn(
        `[fetchMoneypuckGame] Network error for gameId=${gameId}: ${errorMessage} (this may be a network connectivity issue)`
      );
    } else {
      console.error(
        `[fetchMoneypuckGame] Failed to fetch MoneyPuck data for gameId=${gameId}: ${errorMessage}`
      );
    }
    // On network or other unexpected errors, also treat as "no MP data" so the rest
    // of the ingestion pipeline (NHL + NST) can continue.
    return null;
  }
}

