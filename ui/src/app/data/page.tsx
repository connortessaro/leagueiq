"use client";

import { useEffect, useState } from "react";

const TABLES = [
  "matches",
  "focus_items",
  "reviews",
  "live_tips",
  "match_rules",
  "features",
  "events",
  "accounts",
] as const;

type Row = Record<string, unknown>;

function DataTable({ table }: { table: string }) {
  const [rows, setRows] = useState<Row[] | null>(null);

  useEffect(() => {
    fetch(`/api/data/${table}`)
      .then((r) => r.json())
      .then((data) => setRows(data.rows));
  }, [table]);

  if (rows === null) return <p className="text-neutral-500">loading...</p>;
  if (rows.length === 0) return <p className="text-neutral-500">empty</p>;

  const columns = Object.keys(rows[0]);
  return (
    <div className="max-h-[70vh] overflow-auto rounded-lg border">
      <table className="w-full text-left text-xs">
        <thead className="sticky top-0 bg-neutral-900">
          <tr>
            {columns.map((column) => (
              <th key={column} className="border-b p-2 font-medium">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-neutral-800">
              {columns.map((column) => (
                <td key={column} className="p-2 text-neutral-400">
                  {row[column] === null ? "—" : String(row[column])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function DataPage() {
  const [active, setActive] = useState<string>("matches");

  return (
    <main className="mx-auto max-w-6xl p-8">
      <h1 className="text-2xl font-semibold">Stored data</h1>
      <div className="mt-6 flex flex-wrap gap-2">
        {TABLES.map((table) => (
          <button
            key={table}
            onClick={() => setActive(table)}
            className={`rounded-md border px-3 py-1 text-sm ${
              active === table
                ? "border-neutral-300 bg-neutral-800"
                : "border-neutral-800 hover:bg-neutral-900"
            }`}
          >
            {table}
          </button>
        ))}
      </div>
      <div className="mt-4">
        <DataTable table={active} />
      </div>
      <p className="mt-3 text-xs text-neutral-500">
        newest first, capped at 500 rows
      </p>
      <a href="/" className="mt-4 inline-block text-sm underline">
        back
      </a>
    </main>
  );
}
