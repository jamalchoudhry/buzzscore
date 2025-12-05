/**
 * Canonical player position types.
 */
export type PlayerPosition = "C" | "LW" | "RW" | "D" | "G" | "F";

/**
 * Normalizes a raw position value to a canonical PlayerPosition.
 * 
 * Rules:
 * - Only accepts strings (returns undefined for non-strings)
 * - Normalizes "L" → "LW", "R" → "RW"
 * - Accepts canonical positions: "C", "LW", "RW", "D", "G"
 * - Returns "F" as fallback for generic forwards
 * - Rejects numeric values (e.g., "59.6333", "21.4") by returning undefined
 * - Trims and uppercases input
 * 
 * @param raw - Raw position value from CSV, API, etc.
 * @returns Canonical position or undefined if invalid/numeric
 */
export function normalizePosition(raw: unknown): PlayerPosition | undefined {
  // Only accept strings
  if (typeof raw !== 'string') {
    return undefined;
  }

  // Trim and uppercase
  const normalized = raw.trim().toUpperCase();

  // Reject empty strings
  if (!normalized) {
    return undefined;
  }

  // Reject numeric values (common issue: TOI values leaked into position field)
  // Matches: "59.6333", "21.4", "123", etc.
  if (/^\d+(\.\d+)?$/.test(normalized)) {
    return undefined;
  }

  // Normalize common variations
  if (normalized === 'L' || normalized === 'LEFT' || normalized === 'LEFTWING') {
    return 'LW';
  }
  if (normalized === 'R' || normalized === 'RIGHT' || normalized === 'RIGHTWING') {
    return 'RW';
  }
  if (normalized === 'C' || normalized === 'CENTER') {
    return 'C';
  }
  if (normalized === 'D' || normalized === 'DEF' || normalized === 'DEFENSE' || normalized === 'DEFENCEMAN') {
    return 'D';
  }
  if (normalized === 'G' || normalized === 'GOALIE' || normalized === 'GOALKEEPER' || normalized === 'GOALTENDER') {
    return 'G';
  }
  if (normalized === 'F' || normalized === 'FORWARD') {
    return 'F';
  }

  // If it's already a canonical position, return it
  if (['C', 'LW', 'RW', 'D', 'G', 'F'].includes(normalized)) {
    return normalized as PlayerPosition;
  }

  // Unknown/invalid position - return undefined
  return undefined;
}

/**
 * Validates that a position is one of the canonical positions.
 * @param pos - Position to validate
 * @returns true if valid canonical position
 */
export function isValidPosition(pos: unknown): pos is PlayerPosition {
  return typeof pos === 'string' && ['C', 'LW', 'RW', 'D', 'G', 'F'].includes(pos);
}

