import { dateText } from "@/lib/format";

export type TableData = {
  columns: string[];
  numeric: boolean[];
  cells: (string | null)[][];
};

export const STORED_TABLES = [
  "matches",
  "focus_items",
  "reviews",
  "live_tips",
  "match_rules",
  "features",
  "events",
  "accounts",
  "match_participants",
  "participant_frames",
  "champion_kills",
  "ward_events",
  "item_purchases",
  "towers_destroyed",
];

const DECIMALS = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 3,
  useGrouping: false,
});

export function cellText(
  column: string,
  value: unknown,
  timeZone?: string,
): string | null {
  if (value === null || value === undefined) return null;
  if (column === "match_date" && typeof value === "number")
    return dateText(value, timeZone);
  if (column === "created_at" && typeof value === "number")
    return dateText(value * 1000, timeZone);
  if (column === "win") return value ? "Win" : "Loss";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number")
    return Number.isInteger(value) ? String(value) : DECIMALS.format(value);
  return String(value);
}

export type TableState =
  | { kind: "loading" }
  | { kind: "failed"; message: string }
  | { kind: "ready"; data: TableData };

export function tableState(
  ok: boolean,
  status: number,
  body: Partial<TableData> & { error?: string },
): TableState {
  if (!ok) return { kind: "failed", message: body.error ?? `HTTP ${status}` };
  if (
    !Array.isArray(body.columns) ||
    !Array.isArray(body.numeric) ||
    !Array.isArray(body.cells)
  ) {
    return {
      kind: "failed",
      message: "The server sent a table in an unknown shape.",
    };
  }
  return {
    kind: "ready",
    data: { columns: body.columns, numeric: body.numeric, cells: body.cells },
  };
}

export function tableData(
  rows: Record<string, unknown>[],
  timeZone?: string,
): TableData {
  if (rows.length === 0) return { columns: [], numeric: [], cells: [] };
  const columns = Object.keys(rows[0]);
  const numeric = columns.map(
    (column) =>
      column !== "match_date" &&
      column !== "created_at" &&
      column !== "win" &&
      rows.some((row) => typeof row[column] === "number"),
  );
  const cells = rows.map((row) =>
    columns.map((column) => cellText(column, row[column], timeZone)),
  );
  return { columns, numeric, cells };
}
