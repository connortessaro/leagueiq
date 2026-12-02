import { one, rows } from "@/lib/db";
import {
  type MatchResult,
  deathsPer10,
  findCaptureSession,
  gameStartMs,
  matchResult,
} from "@/lib/format";

export type MatchRow = {
  match_id: string;
  match_date: number;
  game_duration: number;
  champion_name: string;
  kills: number;
  deaths: number;
  assists: number;
  win: number | null;
  vision_score: number | null;
  game_cs_per_minute: number | null;
  gold_diff_at_15: number | null;
  xp_at_10: number | null;
  level_at_10: number | null;
  cs_at_10: number | null;
  gold_at_10: number | null;
  kill_participation: number | null;
  total_damage_dealt_to_champions: number | null;
  gold_earned: number | null;
};

export type Match = MatchRow & { result: MatchResult };

export type RuleRow = { rule_name: string; severity: number };

export type ReviewRow = {
  match_id: string;
  review: string;
  focus_rule: string | null;
  focus_text: string | null;
  coach_lines: string | null;
  created_at: number;
};

export type DrillRow = {
  id: number;
  match_id: string | null;
  rule_name: string;
  text: string;
  status: string;
  checked_match_id: string | null;
  created_at: number | null;
  source_champion: string | null;
  checked_champion: string | null;
};

export type CaptureMark = {
  bucket: number;
  game_time: number;
  level: number;
  cs: number;
  kills: number;
  deaths: number;
  assists: number;
};

export type MatchDetail = {
  match: Match;
  rules: RuleRow[];
  review: ReviewRow | null;
  drillsGraded: DrillRow[];
  marks: CaptureMark[];
};

export type TrendPoint = {
  match_id: string;
  match_date: number;
  champion_name: string;
  result: MatchResult;
  deaths_per_10: number | null;
  cs_per_min: number | null;
  vision_per_min: number | null;
  gold_diff_at_15: number | null;
  xp_at_10: number | null;
};

const MATCH_COLUMNS = `match_id, match_date, game_duration, champion_name, kills, deaths,
  assists, win, vision_score, game_cs_per_minute, gold_diff_at_15, xp_at_10, level_at_10,
  cs_at_10, gold_at_10, kill_participation, total_damage_dealt_to_champions, gold_earned`;

const DRILL_SELECT = `SELECT f.id, f.match_id, f.rule_name, f.text, f.status,
    f.checked_match_id, f.created_at,
    source.champion_name AS source_champion,
    checked.champion_name AS checked_champion
  FROM focus_items f
  LEFT JOIN matches source ON source.match_id = f.match_id
  LEFT JOIN matches checked ON checked.match_id = f.checked_match_id`;

function withResult(row: MatchRow): Match {
  return { ...row, result: matchResult(row.win) };
}

export function recentMatches(limit = 30): Match[] {
  return rows<MatchRow>(
    `SELECT ${MATCH_COLUMNS} FROM matches ORDER BY match_date DESC LIMIT ?`,
    [limit],
  ).map(withResult);
}

export function matchDetail(matchId: string): MatchDetail | null {
  const row = one<MatchRow>(`SELECT ${MATCH_COLUMNS} FROM matches WHERE match_id = ?`, [
    matchId,
  ]);
  if (!row) return null;
  const rules = rows<RuleRow>(
    "SELECT rule_name, severity FROM match_rules WHERE match_id = ? ORDER BY severity DESC, rule_name",
    [matchId],
  );
  const review = one<ReviewRow>("SELECT * FROM reviews WHERE match_id = ?", [matchId]) ?? null;
  const drillsGraded = rows<DrillRow>(`${DRILL_SELECT} WHERE f.checked_match_id = ? ORDER BY f.id DESC`, [
    matchId,
  ]);
  const sessionKeys = rows<{ session_key: number }>(
    "SELECT DISTINCT session_key FROM capture_marks",
  ).map((r) => Number(r.session_key));
  const session = findCaptureSession(
    sessionKeys,
    gameStartMs(row.match_id, row.match_date, row.game_duration),
  );
  const marks =
    session === null
      ? []
      : rows<CaptureMark>(
          `SELECT bucket, game_time, level, cs, kills, deaths, assists
           FROM capture_marks WHERE session_key = ? ORDER BY bucket`,
          [session],
        );
  return { match: withResult(row), rules, review, drillsGraded, marks };
}

export function openDrill(): DrillRow | null {
  return one<DrillRow>(`${DRILL_SELECT} WHERE f.status = 'open' ORDER BY f.id DESC LIMIT 1`) ?? null;
}

export function drillHistory(limit = 50): DrillRow[] {
  return rows<DrillRow>(`${DRILL_SELECT} ORDER BY f.id DESC LIMIT ?`, [limit]);
}

export function latestReview(): ReviewRow | null {
  return one<ReviewRow>("SELECT * FROM reviews ORDER BY created_at DESC LIMIT 1") ?? null;
}

export function trendSeries(limit = 20): TrendPoint[] {
  return recentMatches(limit)
    .reverse()
    .map((match) => ({
      match_id: match.match_id,
      match_date: match.match_date,
      champion_name: match.champion_name,
      result: match.result,
      deaths_per_10: deathsPer10(match.deaths, match.game_duration),
      cs_per_min: match.game_cs_per_minute,
      vision_per_min:
        match.vision_score === null || !match.game_duration
          ? null
          : match.vision_score / (match.game_duration / 60),
      gold_diff_at_15: match.gold_diff_at_15,
      xp_at_10: match.xp_at_10,
    }));
}
