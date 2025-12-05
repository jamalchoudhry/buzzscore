import fs from 'fs/promises';
import path from 'path';
import { parse } from 'csv-parse/sync';
import type { RawNstRow } from '../types/RawNstRow';
import type { CsvRow } from '../mappers/mapCsvRowToRawNstRow';
import { mapCsvRowToRawNstRow } from '../mappers/mapCsvRowToRawNstRow';
import { filterRawNstRows } from '../filter/filterRawNstRows';

/**
 * Fetches raw game data from Natural Stat Trick by reading cleaned CSV files.
 * 
 * The CSV files are created by the Python scraper and cleaned by clean_nst_raw_csv().
 * They are stored at: out/puckiq/game_{nstGameId}_raw.csv
 * 
 * @param gameId - Full NHL game ID (e.g., "2025020349") or NST game ID (e.g., "20349")
 * @returns Array of RawNstRow objects, or empty array if file not found
 */
export async function fetchNstGame(gameId: string): Promise<RawNstRow[]> {
  const idStr = String(gameId).trim();
  if (!idStr) {
    console.warn(`[fetchNstGame] Empty gameId provided`);
    return [];
  }

  // Try both file naming formats:
  // 1. Full game ID format: game_2025020357_raw.csv
  // 2. Short NST format: game_20357_raw.csv (last 5 digits)
  const nstGameId = idStr.slice(-5);
  const fullGameId = idStr;
  
  // process.cwd() is frontend/ when running from Next.js, so go up one level to workspace root
  const workspaceRoot = process.cwd().endsWith('frontend') 
    ? path.join(process.cwd(), '..')
    : process.cwd();
  
  const possiblePaths = [
    path.join(workspaceRoot, 'out', 'puckiq', `game_${fullGameId}_raw.csv`),
    path.join(workspaceRoot, 'out', 'puckiq', `game_${nstGameId}_raw.csv`),
  ];

  let fileContent: string;
  let csvPath: string | null = null;
  
  for (const tryPath of possiblePaths) {
    try {
      fileContent = await fs.readFile(tryPath, 'utf8');
      csvPath = tryPath;
      break;
    } catch (err: any) {
      // Continue to next path
      continue;
    }
  }

  if (!csvPath) {
    // If neither file exists, return empty array so ingestGame can proceed with other sources
    console.warn(
      `[fetchNstGame] CSV not found for gameId=${gameId} (tried game_${fullGameId}_raw.csv and game_${nstGameId}_raw.csv)`
    );
    return [];
  }

  // Parse CSV into an array of objects keyed by column header
  let records: CsvRow[];
  try {
    records = parse(fileContent, {
      columns: true,
      skip_empty_lines: true,
      trim: true,
      relax_column_count: true, // Handle inconsistent column counts
    }) as CsvRow[];
  } catch (err: any) {
    console.error(`[fetchNstGame] Failed to parse CSV for gameId=${gameId}: ${err?.message}`);
    return [];
  }

  if (records.length === 0) {
    console.warn(`[fetchNstGame] Parsed 0 records for gameId=${gameId} (NST id=${nstGameId})`);
    return [];
  }

  const headerKeys = Object.keys(records[0] ?? {});
  console.log(
    `[fetchNstGame] Parsed ${records.length} NST records for gameId=${gameId} (NST id=${nstGameId}) with ${headerKeys.length} columns`
  );

  // Map CSV rows to RawNstRow using the dedicated mapper
  const rawRows: RawNstRow[] = records.map(mapCsvRowToRawNstRow);

  // Filter out junk rows using the dedicated filter
  const filtered: RawNstRow[] = filterRawNstRows(rawRows);

  console.log(
    `[fetchNstGame] Filtered NST rows from ${rawRows.length} → ${filtered.length} for gameId=${gameId} (NST id=${nstGameId})`
  );

  return filtered;
}
