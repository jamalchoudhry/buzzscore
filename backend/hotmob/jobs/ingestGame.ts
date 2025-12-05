import type { MergedGame } from '../types/MergedGame';
import { ratePlayerGame, type TeamContext } from '../ratings/ratePlayerGame';
import { fetchGameEvents } from '../fetchers/fetchGameEvents';
import { buildPlayerEventSummaries } from '../merge/buildPlayerEventSummaries';
import type { StrengthSituation } from '../types/RawNstRow';
import { fetchNstGame } from '../fetchers/fetchNstGame';
import { fetchMoneypuckGame } from '../fetchers/fetchMoneypuckGame';
import { fetchNhlGame } from '../fetchers/fetchNhlGame';
import {
  mapNstRowToOnIceOrIndividual,
  type NstOnIcePartial,
  type NstIndividualPartial,
} from '../mappers/mapNstToPartialPlayer';
import { mapMoneypuckToPartialPlayer } from '../mappers/mapMoneypuckToPartialPlayer';
import { mapNhlPlayersToPartials, type NhlPartial } from '../mappers/mapNhlToPartialPlayer';
import { mergePlayerParts } from '../merge/mergePlayerParts';
import { mergeGameMeta } from '../merge/mergeGameMeta';
import { saveGameToJson } from '../store/saveGameToJson';
import { validateMergedGame } from '../validate/validateMergedGame';
import { filterMergedPlayers } from '../filter/filterMergedPlayers';
import { normalizePosition } from '../util/normalizePosition';

/**
 * Orchestrates the complete ingestion pipeline for a game.
 * 
 * 1. Fetches raw data from all sources (NST, MoneyPuck, NHL)
 * 2. Maps each source to partial PlayerGameStats
 * 3. Merges partials into complete PlayerGameStats[]
 * 4. Builds GameMeta from NHL data
 * 5. Saves merged data to JSON files
 * 6. Returns the merged game for logging/testing
 */
export async function ingestGame(gameId: string): Promise<MergedGame> {
  console.log(`[Ingest] Starting ingestion for game ${gameId}`);

  // Step 1: Fetch from all sources
  const [nstRows, mpRowsRaw, nhlRaw] = await Promise.all([
    fetchNstGame(gameId),
    fetchMoneypuckGame(gameId),
    fetchNhlGame(gameId),
  ]);

  // MoneyPuck fetch now returns null when JSON is not available (404, network issues, etc.).
  // Treat that as "no MP data" but allow the rest of the pipeline (NHL + NST) to proceed.
  const mpRows = mpRowsRaw ?? [];

  if (mpRowsRaw === null) {
    console.info(
      `[Ingest] MoneyPuck data unavailable for game ${gameId} (fetchMoneypuckGame returned null). Continuing with NST + NHL only.`
    );
  }

  console.log(
    `[Ingest] Fetched: NST=${nstRows.length} rows, MP=${mpRows.length} rows, NHL=${nhlRaw ? 'yes' : 'no'}`
  );

  // Step 2: Map NST rows to on-ice or individual partials
  const nstMapped = nstRows.map(mapNstRowToOnIceOrIndividual);
  
  // Group NST partials by player key AND situation
  // Now we keep all situations per player, and AGGREGATE multiple rows per situation
  // NST returns multiple rows per player per situation (one per shift/line combination)
  // We need to sum them up to get total stats for that situation
  const nstOnIceByPlayerAndSituation = new Map<string, Map<StrengthSituation, NstOnIcePartial[]>>();
  const nstIndividualByPlayer = new Map<string, NstIndividualPartial>();

  // Helper to aggregate multiple on-ice partials for the same player and situation
  // NST may return multiple rows per player per situation (one per shift/line combination)
  // Strategy: Use the row with maximum TOI as it represents the situation totals
  // 
  // Note: NST shows situation-specific on-ice stats (CF, CA, xGF, xGA) in separate tables.
  // Each situation (ALL, EV5v5, PP, PK) should have different stats. If stats are identical
  // across situations, it may indicate that NST is showing the same data in all tables,
  // or that the Python scraper needs to be updated to correctly extract situation-specific data.
  function aggregateOnIcePartials(partials: NstOnIcePartial[]): NstOnIcePartial {
    if (partials.length === 0) {
      throw new Error('Cannot aggregate empty partials array');
    }
    if (partials.length === 1) {
      return partials[0];
    }
    
    // Find the row with maximum TOI (most likely represents situation totals)
    // Also consider CF+CA (event activity) as a tiebreaker
    let bestPartial = partials[0];
    let maxToi = partials[0].icetime.total;
    let maxActivity = (partials[0].onIce.cf + partials[0].onIce.ca) || 0;
    
    for (const partial of partials.slice(1)) {
      const toi = partial.icetime.total;
      const activity = (partial.onIce.cf + partial.onIce.ca) || 0;
      
      // Prefer row with higher TOI, or if TOI is similar, prefer higher activity
      if (toi > maxToi || (Math.abs(toi - maxToi) < 0.1 && activity > maxActivity)) {
        bestPartial = partial;
        maxToi = toi;
        maxActivity = activity;
      }
    }
    
    // Use the best partial (maximum TOI row) as the representative for this situation
    // This avoids summing duplicate rows and gives us the situation totals directly
    return bestPartial;
  }

  nstMapped.forEach((mapped) => {
    if (mapped.type === 'onIce') {
      // Group by player key, then by situation
      // Each player can have multiple situations (ALL, EV5v5, PP, PK)
      // AND multiple rows per situation (one per shift/line combination)
      let playerSituations = nstOnIceByPlayerAndSituation.get(mapped.playerKey);
      if (!playerSituations) {
        playerSituations = new Map();
        nstOnIceByPlayerAndSituation.set(mapped.playerKey, playerSituations);
      }
      
      // Collect all partials for this situation (we'll aggregate them later)
      const situation = mapped.partial.situation;
      let partialsForSituation = playerSituations.get(situation);
      if (!partialsForSituation) {
        partialsForSituation = [];
        playerSituations.set(situation, partialsForSituation);
      }
      partialsForSituation.push(mapped.partial);
    } else {
      // Individual stats: merge across all situations (they should be the same)
      const existing = nstIndividualByPlayer.get(mapped.playerKey);
      if (!existing) {
        nstIndividualByPlayer.set(mapped.playerKey, mapped.partial);
      } else {
        // Merge: take max of each stat (individual stats should be consistent across situations)
        // For ixG, sum across situations (ixG can vary per situation and should be aggregated)
        const merged: NstIndividualPartial = {
          playerKey: mapped.playerKey,
          individual: {
            goals: Math.max(
              existing.individual.goals,
              mapped.partial.individual.goals
            ),
            assists: Math.max(
              existing.individual.assists,
              mapped.partial.individual.assists
            ),
            points: Math.max(
              existing.individual.points,
              mapped.partial.individual.points
            ),
            shots: Math.max(
              existing.individual.shots,
              mapped.partial.individual.shots
            ),
            // ixG: sum across situations (each situation contributes to total ixG)
            ixg: (existing.individual.ixg ?? 0) + (mapped.partial.individual.ixg ?? 0),
          },
        };
        nstIndividualByPlayer.set(mapped.playerKey, merged);
      }
    }
  });
  
  // Now aggregate all partials for each player/situation combination
  const nstOnIceByPlayerAndSituationAggregated = new Map<string, Map<StrengthSituation, NstOnIcePartial>>();
  nstOnIceByPlayerAndSituation.forEach((situations, playerKey) => {
    const aggregatedSituations = new Map<StrengthSituation, NstOnIcePartial>();
    situations.forEach((partials, situation) => {
      aggregatedSituations.set(situation, aggregateOnIcePartials(partials));
    });
    nstOnIceByPlayerAndSituationAggregated.set(playerKey, aggregatedSituations);
  });
  
  // DEBUG: Log situation-specific stats for sample players (especially Lucas Raymond for game 20361)
  console.log('\n[DEBUG] Situation-specific stats per player:');
  let debugPlayerCount = 0;
  for (const [playerKey, situations] of nstOnIceByPlayerAndSituationAggregated.entries()) {
    if (debugPlayerCount >= 3) break; // Only log first 3 players
    const firstPartial = Array.from(situations.values())[0];
    if (!firstPartial) continue;
    
    const playerName = firstPartial.name;
    // For game 20361, specifically log Lucas Raymond
    if (gameId === '2025020361' && playerName.toLowerCase().includes('raymond')) {
      console.log(`\n[DEBUG] ${playerName} (game ${gameId}) situation breakdown:`);
      for (const [situation, partial] of situations.entries()) {
        const toiMinutes = partial.icetime.total;
        const toiFormatted = `${Math.floor(toiMinutes)}:${Math.floor((toiMinutes % 1) * 60).toString().padStart(2, '0')}`;
        console.log(`  ${situation}: TOI=${toiFormatted}, CF=${partial.onIce.cf}, CA=${partial.onIce.ca}, CF%=${partial.onIce.cfPercent?.toFixed(1)}%, xGF=${partial.onIce.xgf.toFixed(2)}, xGA=${partial.onIce.xga.toFixed(2)}`);
      }
    }
    debugPlayerCount++;
  }
  
  // Convert to the old format for compatibility with existing code
  // We'll pick the "best" on-ice partial (ALL situation, or highest TOI) for backward compatibility
  const nstOnIceByPlayer = new Map<string, NstOnIcePartial>();
  nstOnIceByPlayerAndSituationAggregated.forEach((situations, playerKey) => {
    // Prefer ALL situation, then EV5v5, then highest TOI
    let best: NstOnIcePartial | null = null;
    for (const sit of ['ALL', 'EV5v5', 'PP', 'PK'] as StrengthSituation[]) {
      const partial = situations.get(sit);
      if (partial) {
        best = partial;
        break;
      }
    }
    // If no preferred situation found, pick the one with highest TOI
    if (!best) {
      let maxToi = 0;
      for (const partial of situations.values()) {
        if (partial.icetime.total > maxToi) {
          maxToi = partial.icetime.total;
          best = partial;
        }
      }
    }
    if (best) {
      nstOnIceByPlayer.set(playerKey, best);
    }
  });

  // Step 3: Map other sources to partials
  const mpPartials = mpRows.map(mapMoneypuckToPartialPlayer);
  const nhlPartials = nhlRaw ? mapNhlPlayersToPartials(nhlRaw) : [];

  // Helper to normalize names for matching
  // Handles full names ("Filip Forsberg"), abbreviated ("F. Forsberg"), and reversed ("Forsberg, Filip")
  function makeNameKey(name: string): string {
    // a) Lowercase and trim
    let cleaned = name.trim().toLowerCase();
    
    // c) Remove punctuation (periods, commas, apostrophes, etc.) but keep spaces
    cleaned = cleaned.replace(/[.,'`]/g, '');
    
    // d) Handle comma-swapping: "forsberg, filip" → "filip forsberg"
    if (cleaned.includes(',')) {
      const parts = cleaned.split(',').map(p => p.trim()).filter(p => p);
      if (parts.length === 2) {
        cleaned = `${parts[1]} ${parts[0]}`;
      }
    }
    
    // e) Split on whitespace into tokens
    const tokens = cleaned.split(/\s+/).filter(t => t.length > 0);
    
    // If fewer than 2 tokens, return cleaned string as fallback
    if (tokens.length < 2) {
      return cleaned.replace(/\s+/g, '');
    }
    
    // f) Extract first initial and last name
    const firstToken = tokens[0];
    const lastToken = tokens[tokens.length - 1];
    const firstInitial = firstToken[0];
    
    // g) Return key: `${firstInitial}${lastToken}`
    return `${firstInitial}${lastToken}`;
  }

  // Create lookup maps for NHL and MoneyPuck partials by normalized name
  const nhlByName = new Map<string, NhlPartial>();
  for (const p of nhlPartials) {
    const key = makeNameKey(p.name);
    // If multiple players with same name exist, prefer the one we haven't seen
    if (!nhlByName.has(key)) {
      nhlByName.set(key, p);
    }
  }

  const mpByName = new Map<string, ReturnType<typeof mapMoneypuckToPartialPlayer>>();
  for (const p of mpPartials) {
    const key = makeNameKey(p.name);
    // If multiple players with same name exist, prefer the one we haven't seen
    if (!mpByName.has(key)) {
      mpByName.set(key, p);
    }
  }

  // DEBUG: Log first 10 NST player names and their keys
  console.log("\n[DEBUG] First 10 NST On-Ice Player Names:");
  let nstCount = 0;
  for (const partial of nstOnIceByPlayer.values()) {
    if (nstCount >= 10) break;
    console.log("[NST]", partial.name, "=>", makeNameKey(partial.name));
    nstCount++;
  }
  
  // Also log from individual partials if we haven't hit 10 yet
  if (nstCount < 10) {
    for (const partial of nstIndividualByPlayer.values()) {
      if (nstCount >= 10) break;
      const [, ...nameParts] = partial.playerKey.split('::');
      const name = nameParts.join('::');
      console.log("[NST]", name, "=>", makeNameKey(name));
      nstCount++;
    }
  }

  // DEBUG: Log first 10 NHL player names and their keys
  console.log("\n[DEBUG] First 10 NHL Player Names:");
  for (let i = 0; i < Math.min(10, nhlPartials.length); i++) {
    const p = nhlPartials[i];
    console.log("[NHL]", p.name, "=>", makeNameKey(p.name));
  }

  // DEBUG: Show all NHL keys in the lookup map
  console.log("\n[DEBUG] All NHL lookup keys:", Array.from(nhlByName.keys()).slice(0, 10));

  // Step 4: Create a map of players by identifier for merging
  // Use name + team as the key (could be improved with better player matching)
  type PlayerKey = string;
  const playerMap = new Map<
    PlayerKey,
    {
      nstOnIce: NstOnIcePartial | null; // Best single on-ice partial (for backward compatibility)
      nstOnIceBySituation: Map<StrengthSituation, NstOnIcePartial>; // All situations per player
      nstIndividual: NstIndividualPartial | null;
      mp: ReturnType<typeof mapMoneypuckToPartialPlayer> | null;
      nhl: NhlPartial | null;
    }
  >();

  // Helper to create consistent player key from name and team
  const makePlayerKey = (name: string, team: string): string => {
    return `${name}_${team}`.toLowerCase();
  };

  // Index NST on-ice partials (both single best and all situations)
  nstOnIceByPlayerAndSituationAggregated.forEach((situations, playerKey) => {
    // Extract name and team from the first available partial
    const firstPartial = Array.from(situations.values())[0];
    if (!firstPartial) return;
    
    const key = makePlayerKey(firstPartial.name, firstPartial.team);
    const existing = playerMap.get(key) || {
      nstOnIce: null,
      nstOnIceBySituation: new Map(),
      nstIndividual: null,
      mp: null,
      nhl: null,
    };
    
    // Store the best single partial (for backward compatibility)
    const bestPartial = nstOnIceByPlayer.get(playerKey);
    if (bestPartial) {
      existing.nstOnIce = bestPartial;
    }
    
    // Store all situations (now properly aggregated)
    situations.forEach((partial, sit) => {
      existing.nstOnIceBySituation.set(sit, partial);
    });
    
    playerMap.set(key, existing);
  });
  
  // Also index the single best partials for backward compatibility
  nstOnIceByPlayer.forEach((partial) => {
    const key = makePlayerKey(partial.name, partial.team);
    const existing = playerMap.get(key);
    if (existing && !existing.nstOnIce) {
      existing.nstOnIce = partial;
    }
  });

  // Index NST individual partials
  // Extract name and team from playerKey (format: "team::name")
  nstIndividualByPlayer.forEach((partial) => {
    const [team, ...nameParts] = partial.playerKey.split('::');
    const name = nameParts.join('::'); // In case name contains "::"
    const key = makePlayerKey(name, team);
    
    const existing = playerMap.get(key) || {
      nstOnIce: null,
      nstOnIceBySituation: new Map(),
      nstIndividual: null,
      mp: null,
      nhl: null,
    };
    existing.nstIndividual = partial;
    playerMap.set(key, existing);
  });

  // Index MoneyPuck partials - but only for goalies
  // Skaters should not get MoneyPuck data (only goalies use it)
  // We'll add MoneyPuck to goalies later when we process them
  // For now, create a lookup map for goalie matching only
  const mpByNameForGoalies = new Map<string, ReturnType<typeof mapMoneypuckToPartialPlayer>>();
  mpPartials.forEach((partial) => {
    const key = makeNameKey(partial.name);
    if (!mpByNameForGoalies.has(key)) {
      mpByNameForGoalies.set(key, partial);
    }
  });

  // Add goalies from NHL API and MoneyPuck
  // Goalies are no longer scraped from NST, so we need to add them from NHL/MP sources
  // NHL API is the primary source for goalie identification (has position='G')
  const goaliesAdded: string[] = [];
  
  nhlPartials.forEach((nhlPartial) => {
    // Check if this NHL player is a goalie
    const isGoalie = normalizePosition(nhlPartial.position) === 'G';
    
    if (isGoalie) {
      const key = makePlayerKey(nhlPartial.name, nhlPartial.team);
      
      // Only add if not already in playerMap (goalies shouldn't be in NST anymore)
      if (!playerMap.has(key)) {
        // Try to find matching MoneyPuck data for this goalie
        // Goalies use MoneyPuck, skaters do not
        const matchedMp = mpByNameForGoalies.get(makeNameKey(nhlPartial.name)) ?? null;
        
        // Create playerMap entry for goalie (no NST data)
        playerMap.set(key, {
          nstOnIce: null, // Goalies don't come from NST
          nstOnIceBySituation: new Map(), // No NST situation data for goalies
          nstIndividual: null, // No NST individual data for goalies
          mp: matchedMp, // MoneyPuck data if available
          nhl: nhlPartial, // NHL data (primary source)
        });
        
        goaliesAdded.push(nhlPartial.name);
      } else {
        // Goalie already exists (shouldn't happen if NST filtering works)
        // Update with NHL data anyway
        const existing = playerMap.get(key);
        if (existing) {
          existing.nhl = nhlPartial;
        }
      }
    }
  });
  
  if (goaliesAdded.length > 0) {
    console.log(`[Ingest] Added ${goaliesAdded.length} goalies from NHL/MP: ${goaliesAdded.join(', ')}`);
  }

  // Index NHL partials by name (we'll match them to NST players during merge)
  // NHL partials will be matched to existing playerMap entries by name
  // We'll add them during the merge step below

  // Step 4: Merge partials into complete PlayerGameStats
  // Match NHL partials to NST players by name lookup
  // Note: MoneyPuck is NOT matched to skaters - only goalies use MoneyPuck
  let nhlMatchCount = 0;
  const totalNstPlayers = playerMap.size;

  const mergedPlayers = Array.from(playerMap.values()).map(({ nstOnIce, nstOnIceBySituation, nstIndividual, mp, nhl }) => {
    // Determine player name from available sources (for matching)
    const playerName = nstOnIce?.name ?? 
                      nhl?.name ?? 
                      (nstIndividual ? nstIndividual.playerKey.split('::').slice(1).join('::') : '');
    
    // If we don't have an NHL partial yet, try to find one by name
    let matchedNhl = nhl;
    if (!matchedNhl && playerName) {
      matchedNhl = nhlByName.get(makeNameKey(playerName)) ?? null;
      if (matchedNhl) nhlMatchCount++;
    }

    // For skaters, mp is always null (we only index MP for goalies).
    // For goalies, mp (if present) contains MoneyPuck advanced metrics.
    const matchedMp = mp;

    return mergePlayerParts(gameId, nstOnIce, nstOnIceBySituation, nstIndividual, matchedMp, matchedNhl);
  });

  // Log matching statistics
  // Note: MoneyPuck is not matched to skaters, only goalies (logged separately)
  console.log(
    `[Ingest] NHL matched: ${nhlMatchCount} / ${totalNstPlayers} NST players (${nhlPartials.length} NHL partials available)`
  );

  // Step 5: Build GameMeta FIRST (so we can use homeTeam/awayTeam for filtering)
  let meta = mergeGameMeta(gameId, nhlRaw);

  // If meta has placeholder teams (HOME/AWAY), try to extract actual teams from player data
  // Note: This only works if players have team info (NST CSV might not have team column)
  if ((meta.homeTeam === 'HOME' || meta.awayTeam === 'AWAY') && mergedPlayers.length > 0) {
    const teamCounts = new Map<string, number>();
    for (const player of mergedPlayers) {
      const team = (player.team || '').trim().toUpperCase();
      if (team && team !== 'UNK' && team !== '') {
        teamCounts.set(team, (teamCounts.get(team) || 0) + 1);
      }
    }
    
    // Get the two most common teams (should be home and away)
    const sortedTeams = Array.from(teamCounts.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 2)
      .map(([team]) => team);
    
    if (sortedTeams.length >= 2) {
      meta = {
        ...meta,
        homeTeam: sortedTeams[1], // Second most common (arbitrary, could be first)
        awayTeam: sortedTeams[0], // Most common
      };
      console.log(`[Ingest] Extracted teams from player data: ${sortedTeams[1]} vs ${sortedTeams[0]}`);
    } else if (sortedTeams.length === 1) {
      meta = {
        ...meta,
        homeTeam: sortedTeams[0],
        awayTeam: sortedTeams[0], // Same team if only one found (shouldn't happen)
      };
      console.log(`[Ingest] Warning: Only found one team (${sortedTeams[0]}) in player data`);
    } else {
      console.warn(`[Ingest] No team info found in player data, players may be filtered out`);
    }
  }

  // Step 6: Assign teams to players first if they don't have team info
  // This must happen BEFORE filtering so we can properly limit per team
  let playersWithTeams = mergedPlayers;
  const playersNeedingTeams = mergedPlayers.filter(p => !p.team || p.team.trim().toUpperCase() === 'UNK' || p.team.trim() === '');
  
  if (playersNeedingTeams.length > 0 && meta.homeTeam !== 'HOME' && meta.awayTeam !== 'AWAY') {
    // Sort by TOI descending to get top players
    const sortedByToi = [...playersNeedingTeams].sort((a, b) => (b.icetime?.total || 0) - (a.icetime?.total || 0));
    
    // Assign teams evenly: first half to away, second half to home
    // Goal: get as close to 20 per team as possible
    const targetPerTeam = 20;
    const splitIndex = Math.min(targetPerTeam, Math.ceil(sortedByToi.length / 2));
    
    playersWithTeams = mergedPlayers.map(p => {
      const needsTeam = !p.team || p.team.trim().toUpperCase() === 'UNK' || p.team.trim() === '';
      if (!needsTeam) return p;
      
      const indexInNeedingList = sortedByToi.findIndex(sp => sp.playerId === p.playerId);
      if (indexInNeedingList === -1) return p;
      
      return {
        ...p,
        team: indexInNeedingList < splitIndex ? meta.awayTeam : meta.homeTeam,
      };
    });
    
    console.log(`[Ingest] Assigned teams to ${playersNeedingTeams.length} players without team info`);
    console.log(`[Ingest] Target: ${targetPerTeam} per team, split at index ${splitIndex}`);
  }

  // Step 7: Filter merged players to select tracked roster (max 20 per team)
  // Now that teams are assigned, filter properly per team
  const filteredPlayers = filterMergedPlayers(playersWithTeams, {
    maxPerTeam: 20,
    maxGoaliesPerTeam: 2,
    minTotalToiSeconds: 1,
    homeTeam: meta.homeTeam,
    awayTeam: meta.awayTeam,
  });

  // Debug logging: show merge and filter results
  console.log(
    `[Ingest] Game ${gameId}: merged ${mergedPlayers.length} players from sources; ` +
      `after filterMergedPlayers → ${filteredPlayers.length}`
  );

  // Show players per team summary
  const teamsSummary = filteredPlayers.reduce<Record<string, number>>((acc, p) => {
    const team = p.team || 'UNK';
    acc[team] = (acc[team] ?? 0) + 1;
    return acc;
  }, {});

  console.log('[Ingest] Players per team:', teamsSummary);
  console.log('[Ingest] Expected teams:', { home: meta.homeTeam, away: meta.awayTeam });

  if (filteredPlayers.length > 0) {
    const samplePlayers = filteredPlayers.slice(0, 3).map((p) => 
      `${p.team || 'UNK'} ${p.name} (${p.position}, ${p.icetime.total}s TOI)`
    );
    console.log(
      '[Ingest] Sample players:',
      samplePlayers.join(', ')
    );
  }

  // Step 7: Sanity checks - validate positions and teams
  
  // Sanity check 1: Validate all positions are canonical
  const positions = new Set(filteredPlayers.map(p => p.position));
  const validPositions = new Set(['C', 'LW', 'RW', 'D', 'G', 'F']);
  const invalidPositions = Array.from(positions).filter(p => !validPositions.has(p));
  
  console.log(`[Sanity] Distinct positions: ${Array.from(positions).sort().join(', ')}`);
  if (invalidPositions.length > 0) {
    console.warn(`[Sanity] ⚠️  Invalid positions found: ${invalidPositions.join(', ')}`);
  }
  
  // Sanity check 2: Validate all teams match expected home/away
  const normalizedHome = (meta.homeTeam || '').trim().toUpperCase();
  const normalizedAway = (meta.awayTeam || '').trim().toUpperCase();
  const expectedTeams = new Set([normalizedHome, normalizedAway].filter(t => t && t !== 'HOME' && t !== 'AWAY'));
  
  if (expectedTeams.size > 0) {
    const teamCounts: Record<string, number> = {};
    const mismatches: string[] = [];
    
    for (const player of filteredPlayers) {
      const playerTeam = (player.team || 'UNK').trim().toUpperCase();
      teamCounts[playerTeam] = (teamCounts[playerTeam] || 0) + 1;
      
      if (!expectedTeams.has(playerTeam) && playerTeam !== 'UNK') {
        mismatches.push(`${player.name} (team: ${playerTeam}, expected: ${Array.from(expectedTeams).join(' or ')})`);
      }
    }
    
    console.log(`[Sanity] Team counts:`, teamCounts);
    console.log(`[Sanity] Expected teams: { home: '${normalizedHome}', away: '${normalizedAway}' }`);
    
    if (mismatches.length > 0) {
      console.warn(`[Sanity] ⚠️  ${mismatches.length} players with team mismatches:`);
      mismatches.slice(0, 5).forEach(m => console.warn(`  - ${m}`));
      if (mismatches.length > 5) {
        console.warn(`  ... and ${mismatches.length - 5} more`);
      }
    }
  }

  // Step 8: Fetch play-by-play events and build per-player event summaries
  let ratedPlayers = filteredPlayers as (typeof filteredPlayers[number] & {
    events?: any;
    rating?: number;
    ratingBreakdown?: any;
  })[];

  try {
    const events = await fetchGameEvents(gameId);
    if (events.length > 0) {
      const summaries = buildPlayerEventSummaries(events);

      ratedPlayers = filteredPlayers.map((player) => {
        // PlayerGameStats.source.nhlId is the canonical NHL player ID when available.
        const nhlIdRaw = (player as any).source?.nhlId;
        const nhlId = typeof nhlIdRaw === 'number' ? nhlIdRaw : parseInt(String(nhlIdRaw || ''), 10);
        const summary = Number.isFinite(nhlId) ? summaries.get(nhlId) ?? null : null;
        return {
          ...player,
          events: summary,
        } as typeof player & { events: typeof summary };
      });
    }
  } catch (err: any) {
    console.warn(
      `[Ingest] Warning: failed to fetch/build event summaries for game ${gameId}: ${err?.message || err}`
    );
    ratedPlayers = filteredPlayers as any;
  }

  // Step 9: Compute single-game ratings for each player
  // For now, we use league-average context values. Team-level context (xGA60, etc.)
  // can be wired in later.
  const teamContext: TeamContext = {
    league_sv: 0.910,
    league_ev_sv: 0.915,
    league_pp_sv: 0.865,
    league_pk_sv: 0.870,
  };

  ratedPlayers = ratedPlayers.map((player) => {
    const ratingResult = ratePlayerGame(player, teamContext);
    return {
      ...player,
      rating: ratingResult.rating,
      // Expose full breakdown so the frontend can show detailed bars if desired
      ratingBreakdown: ratingResult.breakdown,
    } as typeof player & { rating: number; ratingBreakdown: any };
  });

  // Step 10: Create merged game object using rated players
  const merged: MergedGame = { meta, stats: ratedPlayers };
  
  // DEBUG: Log final per-situation stats for Lucas Raymond (game 20361)
  if (gameId === '2025020361') {
    const lucas = ratedPlayers.find(p => p.name.toLowerCase().includes('raymond'));
    if (lucas) {
      console.log(`\n[DEBUG] Final merged stats for ${lucas.name} (game ${gameId}):`);
      console.log(`  TOI: total=${Math.floor(lucas.icetime.total)}:${Math.floor((lucas.icetime.total % 1) * 60).toString().padStart(2, '0')}, ev=${lucas.icetime.ev.toFixed(1)}, pp=${lucas.icetime.pp.toFixed(1)}, pk=${lucas.icetime.pk.toFixed(1)}`);
      console.log(`  onIceByStrength situations:`, Array.from(Object.keys(lucas.onIceByStrength || {})));
      for (const [situation, stats] of Object.entries(lucas.onIceByStrength || {})) {
        if (stats) {
          const cfTotal = stats.cf + stats.ca;
          const cfPct = cfTotal > 0 ? ((stats.cf / cfTotal) * 100).toFixed(1) : 'N/A';
          const xgTotal = stats.xgf + stats.xga;
          const xgfPct = xgTotal > 0 ? ((stats.xgf / xgTotal) * 100).toFixed(1) : 'N/A';
          console.log(`    ${situation}: CF=${stats.cf}/${stats.ca} (${cfPct}%), xGF=${stats.xgf.toFixed(2)}/${stats.xga.toFixed(2)} (${xgfPct}%), GF=${stats.gf || 0}/${stats.ga || 0}`);
        }
      }
    }
  }

  // Step 11: Validate merged game before saving
  const errors = validateMergedGame(merged);
  if (errors.length > 0) {
    console.warn(`[Ingest] Validation errors for game ${gameId}:`);
    for (const err of errors) {
      console.warn(`  - ${err}`);
    }
    // Continue anyway - validation errors are warnings, not fatal
    // In production, you might want to write to a separate "bad" folder or return early
  }

  // Step 12: Save to JSON
  await saveGameToJson(gameId, merged);

  console.log(`[Ingest] Completed ingestion for game ${gameId}: ${filteredPlayers.length} players${errors.length > 0 ? ` (${errors.length} validation warnings)` : ''}`);

  return merged;
}

