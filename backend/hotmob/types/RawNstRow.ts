/**
 * Strength situation types for NST data.
 * 
 * Represents the different strength situations that NST provides:
 * - ALL: All Situations (default, includes all game states)
 * - EV5v5: Even Strength 5v5
 * - PP: Power Play (typically 5v4)
 * - PK: Penalty Kill (typically 4v5)
 * 
 * Future extensions could include: '4v4', '3v3', 'EN' (empty net), 'EN+' (empty net with goalie pulled)
 */
export type StrengthSituation = 'ALL' | 'EV5v5' | 'PP' | 'PK';

/**
 * Raw row structure from Natural Stat Trick scraping.
 * This represents the shape of data as it comes from NST before mapping.
 * 
 * TOI is stored in seconds (numeric). If your source provides "mm:ss" format,
 * convert it before creating RawNstRow.
 * 
 * Each row now represents stats for a specific strength situation.
 * Multiple rows per player are expected (one per situation).
 */
export type RawNstRow = {
  playerName: string;
  team: string;
  position: string;
  
  // Strength situation this row represents
  situation: StrengthSituation;
  
  // Time on ice in seconds (numeric)
  toi: number;
  
  // On-ice stats (for the specific strength situation)
  cf: number; // Corsi For
  ca: number; // Corsi Against
  cfPercent?: number;
  xgf: number; // Expected Goals For
  xga: number; // Expected Goals Against
  xgfPercent?: number;
  ff?: number; // Fenwick For
  fa?: number; // Fenwick Against
  ffPercent?: number;
  sf?: number; // Shots For
  sa?: number; // Shots Against
  sfPercent?: number;
  gf?: number; // Goals For
  ga?: number; // Goals Against
  gfPercent?: number;
  scf?: number; // Scoring Chances For
  sca?: number; // Scoring Chances Against
  scfPercent?: number;
  hdcf?: number; // High Danger Chances For
  hdca?: number; // High Danger Chances Against
  hdcfPercent?: number;
  pdo?: number;
  
  // Individual stats (typically same across all situations, but may vary)
  goals: number;
  assists: number;
  shots: number;
  ixg?: number; // Individual Expected Goals (from NST individual stats tables, per situation)
  
  // TODO: Add more NST-specific fields as needed (iCF, iSCF, iHDCF, etc.)
};

