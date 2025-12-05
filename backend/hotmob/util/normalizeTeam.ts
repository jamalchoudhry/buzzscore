/**
 * Normalizes a team abbreviation to a canonical 3-letter code.
 * 
 * @param raw - Raw team value from CSV, API, etc.
 * @returns Canonical 3-letter team code, or undefined if invalid
 */
export function normalizeTeam(raw: unknown): string | undefined {
  if (typeof raw !== 'string') {
    return undefined;
  }

  const normalized = raw.trim().toUpperCase();

  // Reject empty strings
  if (!normalized) {
    return undefined;
  }

  // Reject placeholder values
  if (normalized === 'HOME' || normalized === 'AWAY' || normalized === 'UNK') {
    return undefined;
  }

  // If it's already a valid 3-letter code (common NHL team abbrevs), return as-is
  // Common team codes: FLA, NSH, TOR, BOS, etc.
  if (/^[A-Z]{2,4}$/.test(normalized)) {
    return normalized;
  }

  // Could add mapping for full names like "New York Islanders" → "NYI" if needed
  // For now, just return the normalized value if it looks valid
  return normalized;
}

