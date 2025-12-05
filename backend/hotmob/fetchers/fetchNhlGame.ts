import type { RawNhlGame } from '../types/RawNhlGame';

/**
 * Fetches raw game data from NHL Web API boxscore endpoint.
 * 
 * Uses the NEW official NHL Web API: https://api-web.nhle.com/v1/gamecenter/{gameId}/boxscore
 * This replaces the old statsapi.web.nhl.com endpoint.
 * 
 * The boxscore includes:
 * - Player stats: goals, assists, points, shots, TOI, PIM, hits, blocks, takeaways, giveaways
 * - Team info: abbreviations, scores, rosters
 * - Game metadata: status, period, time remaining
 * 
 * Reference: https://github.com/Zmalski/NHL-API-Reference
 * 
 * @param gameId - Full NHL game ID (e.g., "2025020349")
 * @returns RawNhlGame object, or null if fetch fails
 */
export async function fetchNhlGame(gameId: string): Promise<RawNhlGame | null> {
  const trimmedId = String(gameId).trim();
  if (!trimmedId) {
    console.warn(`[fetchNhlGame] Empty gameId provided`);
    return null;
  }

  // Use the official NHL Web API endpoint
  const url = `https://api-web.nhle.com/v1/gamecenter/${trimmedId}/boxscore`;

  try {
    const res = await fetch(url, {
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!res.ok) {
      if (res.status === 404) {
        console.warn(
          `[fetchNhlGame] Game not found for gameId=${gameId} (NHL API returned 404)`
        );
      } else {
        console.error(
          `[fetchNhlGame] NHL API error for gameId=${gameId}: ${res.status} ${res.statusText}`
        );
      }
      return null;
    }

    const json = await res.json();

    // Extract team abbreviations and scores from the new API format
    const homeTeamAbbrev = json.homeTeam?.abbrev || 'HOME';
    const awayTeamAbbrev = json.awayTeam?.abbrev || 'AWAY';
    const homeScore = json.homeTeam?.score; // Don't use || 0 - let mergeGameMeta handle undefined
    const awayScore = json.awayTeam?.score;

    // Extract player roster from playerByGameStats structure
    // The new API uses: playerByGameStats.homeTeam.forwards/defencemen/goalies
    const playerByGameStats = json.playerByGameStats || {};
    const homePlayers = playerByGameStats.homeTeam || {};
    const awayPlayers = playerByGameStats.awayTeam || {};

    // Helper to transform player from new API format to RawNhlGame format
    const transformPlayers = (players: any[], teamAbbrev: string): Record<string, any> => {
      const result: Record<string, any> = {};
      for (const player of players || []) {
        const playerId = String(player.playerId || player.id || '');
        if (!playerId) continue;

        // Extract position code - can be directly on player.position or nested in primaryPosition
        // API format: position can be "L", "R", "C", "D", "G" as a string
        const positionCode = (typeof player.position === 'string' ? player.position : null) ||
                           player.primaryPosition?.code || 
                           player.position?.code || 
                           player.position?.abbreviation ||
                           'F';

        // Extract name
        const fullName = (typeof player.name === 'string' ? player.name : null) ||
                        player.name?.default || 
                        `${player.firstName || ''} ${player.lastName || ''}`.trim() ||
                        'Unknown';

        // The new NHL API has stats directly on the player object (not nested)
        // Extract them and structure them for the mapper
        const isGoalie = positionCode === 'G';
        
        // Build skaterStats from top-level fields
        const skaterStats =
          !isGoalie &&
          (player.goals !== undefined ||
            player.assists !== undefined ||
            player.points !== undefined)
            ? {
                goals: player.goals ?? 0,
                assists: player.assists ?? 0,
                points: player.points ?? (player.goals ?? 0) + (player.assists ?? 0),
                shots: player.sog ?? player.shots ?? 0,
                plusMinus: player.plusMinus,
                pim: player.pim ?? player.penaltyMinutes ?? 0,
                hits: player.hits,
                blocked: player.blockedShots ?? player.blocked ?? 0,
                blockedShots: player.blockedShots ?? player.blocked ?? 0,
                takeaways: player.takeaways,
                giveaways: player.giveaways,
                timeOnIce: player.toi,
                toi: player.toi,
                faceoffWins: player.faceoffWins ?? player.faceOffWins,
                faceoffTaken: player.faceoffTaken ?? player.faceOffTaken,
                // Power play / penalty kill stats if available
                powerPlayGoals: player.powerPlayGoals,
              }
            : undefined;

        // Goalie stats come from playerByGameStats.*.goalies[*]
        // Example fields (observed in raw JSON):
        //  evenStrengthShotsAgainst, powerPlayShotsAgainst, shorthandedShotsAgainst,
        //  evenStrengthGoalsAgainst, powerPlayGoalsAgainst, shorthandedGoalsAgainst,
        //  shotsAgainst, saves, savePctg, goalsAgainst, toi, decision
        let goalieStats: any = undefined;
        if (isGoalie) {
          const evenShots = player.evenStrengthShotsAgainst ?? 0;
          const ppShots = player.powerPlayShotsAgainst ?? 0;
          const pkShots = player.shorthandedShotsAgainst ?? 0;
          const evenGoals = player.evenStrengthGoalsAgainst ?? 0;
          const ppGoals = player.powerPlayGoalsAgainst ?? 0;
          const pkGoals = player.shorthandedGoalsAgainst ?? 0;

          const shots = player.shotsAgainst ?? 0;
          const saves = player.saves ?? 0;

          goalieStats = {
            timeOnIce: player.toi,
            shots,
            saves,
            savePercentage: player.savePctg,
            powerPlayShotsAgainst: ppShots,
            powerPlaySaves: ppShots - ppGoals,
            shortHandedShotsAgainst: pkShots,
            shortHandedSaves: pkShots - pkGoals,
            evenShotsAgainst: evenShots,
            evenSaves: evenShots - evenGoals,
            decision: player.decision,
            goalsAgainst: player.goalsAgainst ?? 0,
          };
        }

        result[playerId] = {
          person: {
            id: parseInt(playerId),
            fullName,
          },
          position: {
            code: positionCode,
            abbreviation: positionCode,
            name: player.primaryPosition?.name || player.position?.name,
          },
          jerseyNumber: player.sweaterNumber,
          // Structure stats for the mapper - prefer nested format if it exists, otherwise use extracted stats
          stats:
            player.stats ||
            (skaterStats || goalieStats
              ? {
                  skaterStats,
                  goalieStats,
                }
              : undefined),
        };
      }
      return result;
    };

    // Combine forwards, defense, and goalies for each team
    // Note: API uses "defense" not "defencemen"
    const homeTeamPlayers = {
      ...transformPlayers(homePlayers.forwards || [], homeTeamAbbrev),
      ...transformPlayers(homePlayers.defense || homePlayers.defencemen || [], homeTeamAbbrev),
      ...transformPlayers(homePlayers.goalies || [], homeTeamAbbrev),
    };

    const awayTeamPlayers = {
      ...transformPlayers(awayPlayers.forwards || [], awayTeamAbbrev),
      ...transformPlayers(awayPlayers.defense || awayPlayers.defencemen || [], awayTeamAbbrev),
      ...transformPlayers(awayPlayers.goalies || [], awayTeamAbbrev),
    };

    // The NHL Web API returns a different structure than statsapi.web.nhl.com
    // Transform it to match RawNhlGame format expected by mergeGameMeta and mapNhlPlayersToPartials
    const transformed: RawNhlGame = {
      gameData: {
        game: {
          pk: parseInt(trimmedId),
        },
        datetime: {
          dateTime: json.startTimeUTC || json.gameDate || '',
        },
        status: {
          abstractGameState: json.gameState === 'OFF' ? 'Final' : json.gameState,
          detailedState: json.gameState || 'Unknown',
        },
      },
      liveData: {
        boxscore: {
          teams: {
            home: {
              team: {
                id: json.homeTeam?.id || 0,
                abbreviation: homeTeamAbbrev,
                abbrev: homeTeamAbbrev,
                name: json.homeTeam?.commonName?.default || json.homeTeam?.placeName?.default || homeTeamAbbrev,
              },
              teamStats: {
                teamSkaterStats: {
                  goals: homeScore,
                },
              },
              players: homeTeamPlayers,
            },
            away: {
              team: {
                id: json.awayTeam?.id || 0,
                abbreviation: awayTeamAbbrev,
                abbrev: awayTeamAbbrev,
                name: json.awayTeam?.commonName?.default || json.awayTeam?.placeName?.default || awayTeamAbbrev,
              },
              teamStats: {
                teamSkaterStats: {
                  goals: awayScore,
                },
              },
              players: awayTeamPlayers,
            },
          },
        },
        linescore: {
          currentPeriod: json.periodDescriptor?.number,
          currentPeriodType: json.periodDescriptor?.periodType,
          currentPeriodTimeRemaining: json.clock?.timeRemaining,
          teams: {
            home: {
              goals: homeScore,
            },
            away: {
              goals: awayScore,
            },
          },
        },
      },
      // Legacy format fallback fields
      teams: {
        home: {
          team: {
            id: json.homeTeam?.id || 0,
            abbreviation: homeTeamAbbrev,
            abbrev: homeTeamAbbrev,
            name: json.homeTeam?.commonName?.default || json.homeTeam?.placeName?.default || homeTeamAbbrev,
          },
          teamStats: {
            teamSkaterStats: {
              goals: homeScore,
            },
          },
          players: homeTeamPlayers,
        },
        away: {
          team: {
            id: json.awayTeam?.id || 0,
            abbreviation: awayTeamAbbrev,
            abbrev: awayTeamAbbrev,
            name: json.awayTeam?.commonName?.default || json.awayTeam?.placeName?.default || awayTeamAbbrev,
          },
          teamStats: {
            teamSkaterStats: {
              goals: awayScore,
            },
          },
          players: awayTeamPlayers,
        },
      },
      homeTeam: {
        abbrev: homeTeamAbbrev,
        name: json.homeTeam?.commonName?.default || json.homeTeam?.placeName?.default || homeTeamAbbrev,
        score: homeScore,
      },
      awayTeam: {
        abbrev: awayTeamAbbrev,
        name: json.awayTeam?.commonName?.default || json.awayTeam?.placeName?.default || awayTeamAbbrev,
        score: awayScore,
      },
      gameState: json.gameState || 'UNKNOWN',
      gameDate: json.gameDate || '',
      period: json.periodDescriptor?.number,
      periodType: json.periodDescriptor?.periodType,
      timeRemaining: json.clock?.timeRemaining,
    };

    // Validate we got valid data
    if (!transformed.gameData && !transformed.homeTeam) {
      console.warn(
        `[fetchNhlGame] Invalid response structure for gameId=${gameId}`
      );
      return null;
    }

    const homePlayerCount = Object.keys(homeTeamPlayers).length;
    const awayPlayerCount = Object.keys(awayTeamPlayers).length;
    
    console.log(
      `[fetchNhlGame] Successfully fetched NHL boxscore for gameId=${gameId} (${awayTeamAbbrev} @ ${homeTeamAbbrev}) - ${homePlayerCount} home players, ${awayPlayerCount} away players`
    );

    return transformed;
  } catch (err: any) {
    // Handle network errors more gracefully
    const errorMessage = err?.message || String(err);
    if (errorMessage.includes('fetch failed') || errorMessage.includes('ECONNREFUSED')) {
      console.warn(
        `[fetchNhlGame] Network error for gameId=${gameId}: ${errorMessage} (this may be a network connectivity issue)`
      );
    } else {
      console.error(
        `[fetchNhlGame] Failed to fetch NHL boxscore for gameId=${gameId}: ${errorMessage}`
      );
    }
    return null;
  }
}

