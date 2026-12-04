import { rows } from "@/lib/db";

export interface RepeatedRule {
  rule_name: string;
  games: number;
  severity: number;
}

export function repeatedRules(limitGames = 10): RepeatedRule[] {
  return rows<RepeatedRule>(
    `
    SELECT mr.rule_name,
           COUNT(*) AS games,
           MAX(mr.severity) AS severity,
           MAX(mr.match_id) AS latest_match_id
    FROM match_rules mr
    JOIN (
      SELECT match_id, puuid FROM matches ORDER BY match_date DESC LIMIT ?
    ) recent ON recent.match_id = mr.match_id AND recent.puuid = mr.puuid
    GROUP BY mr.rule_name
    HAVING COUNT(*) >= 2 AND MAX(mr.severity) >= 3
    ORDER BY games DESC, severity DESC
  `,
    [limitGames],
  );
}
