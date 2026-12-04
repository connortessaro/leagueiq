import { PATTERN_ORDER, PATTERNS, type PatternId } from "@/lib/deaths";

export const VERDICT_GAMES = 10;

export type GameDeaths = {
  matchId: string;
  counts: Record<PatternId, number>;
};

export type Verdict = {
  pattern: PatternId;
  deaths: number;
  totalDeaths: number;
  games: number;
  lastGameMatchId: string;
  lastGameDeaths: number;
  lastGameMatching: number;
};

function deathsIn(counts: Record<PatternId, number>): number {
  return PATTERN_ORDER.reduce((sum, pattern) => sum + counts[pattern], 0);
}

export function pickVerdict(newestFirst: GameDeaths[]): Verdict | null {
  const totals = PATTERN_ORDER.map((pattern) => ({
    pattern,
    count: newestFirst.reduce((sum, game) => sum + game.counts[pattern], 0),
  }));
  const totalDeaths = totals.reduce((sum, entry) => sum + entry.count, 0);
  if (totalDeaths === 0) return null;
  const top = totals.reduce((best, entry) =>
    entry.count > best.count ? entry : best,
  );
  const last = newestFirst[0];
  return {
    pattern: top.pattern,
    deaths: top.count,
    totalDeaths,
    games: newestFirst.length,
    lastGameMatchId: last.matchId,
    lastGameDeaths: deathsIn(last.counts),
    lastGameMatching: last.counts[top.pattern],
  };
}

export function verdictText(verdict: Verdict): string {
  return `${PATTERNS[verdict.pattern].name}: ${verdict.deaths} of your ${verdict.totalDeaths} deaths in your last ${verdict.games} games.`;
}
