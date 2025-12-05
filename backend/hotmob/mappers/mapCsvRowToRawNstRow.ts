import type { RawNstRow, StrengthSituation } from '../types/RawNstRow';
import { normalizePosition } from '../util/normalizePosition';

export type CsvRow = Record<string, unknown>;

/**
 * Converts a value to a number, handling strings, percentages, and edge cases.
 */
function toNumber(value: unknown): number {
  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : 0;
  }
  if (typeof value === 'string') {
    const trimmed = value.trim().replace('%', '');
    const n = parseFloat(trimmed);
    return Number.isFinite(n) ? n : 0;
  }
  return 0;
}

/**
 * Converts TOI from minutes (float) to seconds (integer).
 * The cleaned CSV has TOI as float minutes (e.g., 14.5 = 14:30).
 */
function toiMinutesToSeconds(value: unknown): number {
  const minutes = toNumber(value);
  if (!Number.isFinite(minutes) || minutes < 0) return 0;
  return Math.round(minutes * 60);
}

/**
 * Maps a CSV row to RawNstRow.
 * Handles column name variations and ensures all numeric fields are properly converted.
 * 
 * @param row - CSV row object with string keys and unknown values
 * @param situation - Strength situation for this row (defaults to 'ALL' if not provided)
 * @returns RawNstRow object with normalized field names and types
 */
export function mapCsvRowToRawNstRow(row: CsvRow, situation: StrengthSituation = 'ALL'): RawNstRow {
  // Try to be resilient to slight header variations
  const playerName =
    (row['Player'] as string) ??
    (row['Player Name'] as string) ??
    (row['Name'] as string) ??
    (row['player'] as string) ??
    '';

  let teamRaw =
    (row['Team'] as string) ??
    (row['Tm'] as string) ??
    (row['team'] as string) ??
    '';

  // Normalize team: ensure it's a string, trim, and uppercase
  if (typeof teamRaw !== 'string') teamRaw = '';
  const team = teamRaw.trim().toUpperCase();

  // Extract and validate position - normalizePosition rejects numeric/garbage values
  const positionRaw =
    (row['Position'] as string) ??
    (row['Pos'] as string) ??
    (row['position'] as string) ??
    '';
  const normalizedPosition = normalizePosition(positionRaw);
  // Use normalized position if valid, otherwise empty string (will be filtered/handled later)
  const position = normalizedPosition ?? '';

  // TOI is in float minutes in the CSV, convert to seconds
  const toi = toiMinutesToSeconds(row['TOI'] ?? row['toi']);

  // On-ice stats
  const cf = toNumber(row['CF'] ?? row['cf']);
  const ca = toNumber(row['CA'] ?? row['ca']);
  const xgf = toNumber(row['xGF'] ?? row['xgf'] ?? row['xG_For']);
  const xga = toNumber(row['xGA'] ?? row['xga'] ?? row['xG_Against']);
  const gf = toNumber(row['GF'] ?? row['gf']);
  const ga = toNumber(row['GA'] ?? row['ga']);

  // Optional on-ice stats
  const ff = toNumber(row['FF'] ?? row['ff']);
  const fa = toNumber(row['FA'] ?? row['fa']);
  const sf = toNumber(row['SF'] ?? row['sf']);
  const sa = toNumber(row['SA'] ?? row['sa']);
  const scf = toNumber(row['SCF'] ?? row['scf']);
  const sca = toNumber(row['SCA'] ?? row['sca']);
  const hdcf = toNumber(row['HDCF'] ?? row['hdcf']);
  const hdca = toNumber(row['HDCA'] ?? row['hdca']);

  // Percentage stats (optional)
  const cfPercent = toNumber(row['CF%'] ?? row['CF_Percent'] ?? row['cfPercent']);
  const xgfPercent = toNumber(row['xGF%'] ?? row['xGF_Percent'] ?? row['xgfPercent']);
  const ffPercent = toNumber(row['FF%'] ?? row['FF_Percent'] ?? row['ffPercent']);
  const sfPercent = toNumber(row['SF%'] ?? row['SF_Percent'] ?? row['sfPercent']);
  const gfPercent = toNumber(row['GF%'] ?? row['GF_Percent'] ?? row['gfPercent']);
  const scfPercent = toNumber(row['SCF%'] ?? row['SCF_Percent'] ?? row['scfPercent']);
  const hdcfPercent = toNumber(row['HDCF%'] ?? row['HDCF_Percent'] ?? row['hdcfPercent']);
  const pdo = toNumber(row['PDO'] ?? row['pdo']);

  // Individual stats
  const goals = toNumber(row['Goals'] ?? row['G'] ?? row['goals']);
  const assists = toNumber(row['Assists'] ?? row['A'] ?? row['assists']);
  const shots = toNumber(row['Shots'] ?? row['S'] ?? row['shots']);
  const ixg = toNumber(row['ixG'] ?? row['iXG'] ?? row['ixg'] ?? row['Individual xG']);

  // Extract situation from CSV if present, otherwise use provided parameter
  // The Python scraper adds a 'situation' column when combining multiple situations
  let rowSituation: StrengthSituation = situation;
  if ('situation' in row && row.situation) {
    const sitStr = String(row.situation).trim().toUpperCase();
    // Map common variations to canonical form
    if (sitStr === 'ALL' || sitStr === 'ALL SITUATIONS' || sitStr === '') {
      rowSituation = 'ALL';
    } else if (sitStr === 'EV5V5' || sitStr === '5V5' || sitStr === 'EV') {
      rowSituation = 'EV5v5';
    } else if (sitStr === 'PP' || sitStr === 'POWER PLAY' || sitStr === '5V4') {
      rowSituation = 'PP';
    } else if (sitStr === 'PK' || sitStr === 'PENALTY KILL' || sitStr === '4V5') {
      rowSituation = 'PK';
    } else {
      // Default to provided situation if CSV value is unrecognized
      rowSituation = situation;
    }
  }

  // Build the result object with required fields
  // Note: team is normalized (trimmed, uppercase) but may be empty if not present in CSV
  const result: RawNstRow = {
    playerName: playerName.trim(),
    team, // Already normalized (trimmed, uppercase)
    position: position.trim(),
    situation: rowSituation,
    toi,
    cf,
    ca,
    xgf,
    xga,
    gf,
    ga,
    goals,
    assists,
    shots,
  };

  // Helper to check if any of the given keys exist in the CSV row
  const hasAnyField = (keys: string[]): boolean => {
    return keys.some((key) => key in row && row[key] !== undefined && row[key] !== null && row[key] !== '');
  };

  // Add optional fields if they exist in the CSV row
  // Include them even if the value is 0, as 0 is a valid stat value
  if (hasAnyField(['FF', 'ff'])) result.ff = ff;
  if (hasAnyField(['FA', 'fa'])) result.fa = fa;
  if (hasAnyField(['SF', 'sf'])) result.sf = sf;
  if (hasAnyField(['SA', 'sa'])) result.sa = sa;
  if (hasAnyField(['SCF', 'scf'])) result.scf = scf;
  if (hasAnyField(['SCA', 'sca'])) result.sca = sca;
  if (hasAnyField(['HDCF', 'hdcf'])) result.hdcf = hdcf;
  if (hasAnyField(['HDCA', 'hdca'])) result.hdca = hdca;
  if (hasAnyField(['CF%', 'CF_Percent', 'cfPercent'])) result.cfPercent = cfPercent;
  if (hasAnyField(['xGF%', 'xGF_Percent', 'xgfPercent'])) result.xgfPercent = xgfPercent;
  if (hasAnyField(['FF%', 'FF_Percent', 'ffPercent'])) result.ffPercent = ffPercent;
  if (hasAnyField(['SF%', 'SF_Percent', 'sfPercent'])) result.sfPercent = sfPercent;
  if (hasAnyField(['GF%', 'GF_Percent', 'gfPercent'])) result.gfPercent = gfPercent;
  if (hasAnyField(['SCF%', 'SCF_Percent', 'scfPercent'])) result.scfPercent = scfPercent;
  if (hasAnyField(['HDCF%', 'HDCF_Percent', 'hdcfPercent'])) result.hdcfPercent = hdcfPercent;
  if (hasAnyField(['PDO', 'pdo'])) result.pdo = pdo;
  if (hasAnyField(['ixG', 'iXG', 'ixg', 'Individual xG'])) result.ixg = ixg;

  return result;
}

