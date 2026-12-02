import type { Metadata } from "next";
import { DataTables } from "@/components/data-tables";
import { STORED_TABLES } from "@/lib/data-table";

export const metadata: Metadata = { title: "Stored data" };

export default function DataPage() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <h1 className="text-2xl font-semibold text-balance">Stored data</h1>
      <p className="mt-1 mb-4 max-w-prose text-muted-foreground">
        Every table in the database, read-only, newest first, up to 500 rows
        each.
      </p>
      <DataTables tables={STORED_TABLES} />
    </div>
  );
}
