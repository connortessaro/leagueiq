import { PATTERN_ORDER, PATTERNS, type PatternId } from "@/lib/deaths";

export const VERDICT_GAMES = 10;

export type GameDeaths = { matchId: string; patterns: PatternId[] };

export type Verdict = {
  pattern: PatternId;
  deaths: number;
  totalDeaths: number;
  games: number;
  lastGameMatchId: string;
  lastGameDeaths: number;
  lastGameMatching: number;
};

export function pickVerdict(newestFirst: GameDeaths[]): Verdict | null {
  const all = newestFirst.flatMap((game) => game.patterns);
  if (all.length === 0) return null;
  const counts = PATTERN_ORDER.map((pattern) => ({
    pattern,
    count: all.filter((p) => p === pattern).length,
  }));
  const top = counts.reduce((best, entry) =>
    entry.count > best.count ? entry : best,
  );
  const last = newestFirst[0];
  return {
    pattern: top.pattern,
    deaths: top.count,
    totalDeaths: all.length,
    games: newestFirst.length,
    lastGameMatchId: last.matchId,
    lastGameDeaths: last.patterns.length,
    lastGameMatching: last.patterns.filter((p) => p === top.pattern).length,
  };
}

export function verdictText(verdict: Verdict): string {
  return `${PATTERNS[verdict.pattern].name}: ${verdict.deaths} of your ${verdict.totalDeaths} deaths in your last ${verdict.games} games.`;
}
