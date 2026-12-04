import { gameClock } from "@/lib/chart";
import { type TableData, STORED_TABLES, tableData } from "@/lib/data-table";
import { rows } from "@/lib/db";
import { PATTERNS, deathView } from "@/lib/deaths";
import { matchResult, resultText } from "@/lib/format";
import { matchTimeline } from "@/lib/queries";
import { type TableQuery, buildQuery } from "@/lib/table-query";

const TABLES_KEPT_FROM_COACH = ["accounts"];
const COLUMNS_KEPT_FROM_COACH = ["puuid"];

export const COACH_TABLES = STORED_TABLES.filter(
  (table) => !TABLES_KEPT_FROM_COACH.includes(table),
);

export function tableColumns(table: string): string[] {
  if (!COACH_TABLES.includes(table)) return [];
  return rows<{ name: string }>(`PRAGMA table_info(${table})`)
    .map((column) => column.name)
    .filter((name) => !COLUMNS_KEPT_FROM_COACH.includes(name));
}

export function storedTablesText(): string {
  return COACH_TABLES.map((table) => ({ table, columns: tableColumns(table) }))
    .filter(({ columns }) => columns.length > 0)
    .map(({ table, columns }) => `${table}(${columns.join(", ")})`)
    .join("\n");
}

export function readTable(
  query: TableQuery,
): (TableData & { table: string }) | { error: string } {
  const built = buildQuery(query, tableColumns(query.table), COACH_TABLES);
  if ("error" in built) return built;
  return { table: query.table, ...tableData(rows(built.sql, built.params)) };
}

function roundedUnits(units: number): number {
  return Math.round(units / 100) * 100;
}

export type DeathCounts = {
  total: number;
  byPattern: Record<string, number>;
  byKiller: Record<string, number>;
};

function countBy(values: string[]): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const value of values) counts[value] = (counts[value] ?? 0) + 1;
  return Object.fromEntries(
    Object.entries(counts).toSorted((a, b) => b[1] - a[1]),
  );
}

export function myDeaths(
  lastGames: number,
): TableData & { counts: DeathCounts } {
  const games = rows<{ match_id: string }>(
    `SELECT match_id FROM matches WHERE substr(match_id, 1, 5) != 'LIVE_'
     ORDER BY match_date DESC LIMIT ?`,
    [Math.max(0, lastGames)],
  );
  const deathRows = games.flatMap(({ match_id }) => {
    const review = matchTimeline(match_id);
    const timeline = review?.timeline;
    if (!review || !timeline) return [];
    const game = `${review.match.champion_name} ${resultText(matchResult(review.match.win)).toLowerCase()}`;
    return timeline.deaths.map((death) => {
      const view = deathView(
        death,
        timeline.frames,
        timeline.participants,
        timeline.me,
      );
      const killer = timeline.participants.find(
        (p) => p.participantId === death.killerId,
      );
      return {
        game,
        match_id,
        died_at: gameClock(death.timestamp / 1000),
        pattern: PATTERNS[view.diagnosis.pattern].name,
        region: view.diagnosis.region,
        killer: killer?.championName ?? "Minions or tower",
        assists: death.assistingIds.length,
        nearest_teammate_units: view.nearestAlly
          ? roundedUnits(view.nearestAlly.distance)
          : null,
      };
    });
  });
  return {
    ...tableData(deathRows),
    counts: {
      total: deathRows.length,
      byPattern: countBy(deathRows.map((row) => row.pattern)),
      byKiller: countBy(deathRows.map((row) => row.killer)),
    },
  };
}
