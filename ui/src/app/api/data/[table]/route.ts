import { rows } from "@/lib/db";

const TABLES = new Map<string, string>(Object.entries({
  matches: "matches",
  focus_items: "focus_items",
  live_tips: "live_tips",
  reviews: "reviews",
  match_rules: "match_rules",
  features: "features",
  events: "events",
  accounts: "accounts",
}));

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ table: string }> },
) {
  const { table } = await params;
  const name = TABLES.get(table);
  if (!name) {
    return Response.json({ error: "unknown table" }, { status: 400 });
  }
  const data = rows(`SELECT * FROM ${name} ORDER BY rowid DESC LIMIT 500`);
  return Response.json({ table: name, rows: data });
}
