import { STORED_TABLES, tableData } from "@/lib/data-table";
import { rows, tableStored } from "@/lib/db";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ table: string }> },
) {
  const { table } = await params;
  const name = STORED_TABLES.find((known) => known === table);
  if (!name) {
    return Response.json({ error: "unknown table" }, { status: 400 });
  }
  if (!tableStored(name)) {
    return Response.json(
      { error: `The ${name} table is not stored in this database yet.` },
      { status: 404 },
    );
  }
  const data = rows(`SELECT * FROM ${name} ORDER BY rowid DESC LIMIT 500`);
  return Response.json({ table: name, ...tableData(data) });
}
