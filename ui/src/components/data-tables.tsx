"use client";

import { useEffect, useId, useState } from "react";
import { cn } from "cn";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { type TableData, type TableState, tableState } from "@/lib/data-table";

export function StoredTable({
  table,
  data,
  caption = `${table}, newest first, up to 500 rows`,
}: {
  table: string;
  data: TableData;
  caption?: string;
}) {
  const captionId = useId();
  if (data.columns.length === 0) {
    return <p className="text-muted-foreground">The {table} table is empty.</p>;
  }
  return (
    <div
      role="region"
      aria-labelledby={captionId}
      tabIndex={0}
      className="max-h-[min(70dvh,40rem)] overflow-auto overscroll-contain rounded-lg border"
    >
      <table className="w-full border-separate border-spacing-0 text-left text-xs">
        <caption id={captionId} className="sr-only">
          {caption}
        </caption>
        <thead className="sticky top-0 z-10 bg-muted">
          <tr>
            {data.columns.map((column, index) => (
              <th
                key={column}
                scope="col"
                className={cn(
                  "border-b p-2 font-medium whitespace-nowrap",
                  data.numeric[index] && "text-right",
                )}
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.cells.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {row.map((cell, index) => {
                const Cell = index === 0 ? "th" : "td";
                return (
                  <Cell
                    key={data.columns[index]}
                    scope={index === 0 ? "row" : undefined}
                    className={cn(
                      "max-w-96 truncate border-b p-2 font-normal",
                      data.numeric[index] && "text-right tabular-nums",
                      cell === null && "text-muted-foreground",
                    )}
                  >
                    {cell ?? "none"}
                  </Cell>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TablePanel({ table }: { table: string }) {
  const [state, setState] = useState<TableState>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    fetch(`/api/data/${table}`, { signal: controller.signal })
      .then(async (response) => {
        const body = await response.json();
        setState(tableState(response.ok, response.status, body));
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted)
          setState({ kind: "failed", message: String(error) });
      });
    return () => controller.abort();
  }, [table]);

  if (state.kind === "loading") {
    return (
      <p className="flex items-center gap-2 text-muted-foreground">
        <Spinner /> Reading {table}
      </p>
    );
  }
  if (state.kind === "failed") {
    return (
      <Alert variant="destructive">
        <AlertTitle>The {table} table did not load</AlertTitle>
        <AlertDescription>{state.message}</AlertDescription>
      </Alert>
    );
  }
  return <StoredTable table={table} data={state.data} />;
}

export function DataTables({ tables }: { tables: string[] }) {
  const [active, setActive] = useState(tables[0]);

  return (
    <Tabs value={active} onValueChange={setActive} activationMode="manual">
      <TabsList variant="line" aria-label="Tables">
        {tables.map((table) => (
          <TabsTrigger
            key={table}
            value={table}
            className="min-h-8 pointer-coarse:min-h-11"
          >
            {table}
          </TabsTrigger>
        ))}
      </TabsList>
      {tables.map((table) => (
        <TabsContent key={table} value={table} className="mt-2">
          <TablePanel table={table} />
        </TabsContent>
      ))}
    </Tabs>
  );
}
