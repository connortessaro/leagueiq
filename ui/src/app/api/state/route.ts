import { rows } from "@/lib/db";

export async function GET() {
  const matches = rows(
    `SELECT match_id, match_date, game_duration, champion_name, kills, deaths,
            assists, win, vision_score, gold_diff_at_15, game_cs_per_minute,
            level_at_10, cs_at_10, gold_at_10
     FROM matches ORDER BY match_date DESC LIMIT 30`,
  );
  const focus = rows(
    `SELECT id, rule_name, text, status, checked_match_id, created_at
     FROM focus_items ORDER BY id DESC LIMIT 10`,
  );
  const reviews = rows(
    `SELECT match_id, review, focus_rule, coach_lines, created_at
     FROM reviews ORDER BY created_at DESC LIMIT 10`,
  );
  const liveTips = rows(
    `SELECT match_id, game_time_seconds, tip, created_at
     FROM live_tips ORDER BY id DESC LIMIT 15`,
  );
  return Response.json({ matches, focus, reviews, liveTips });
}
