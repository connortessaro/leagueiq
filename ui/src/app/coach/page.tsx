import type { Metadata } from "next";
import { Coach } from "@/components/coach-chat";
import { DataTables } from "@/components/data-tables";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { STORED_TABLES } from "@/lib/data-table";

export const metadata: Metadata = { title: "Coach" };

export default function CoachPage() {
  return (
    <Tabs defaultValue="ask" className="absolute inset-0 flex flex-col gap-0">
      <div className="mx-auto flex w-full max-w-3xl flex-wrap items-center justify-between gap-3 px-4 pt-4">
        <h1 className="text-2xl font-semibold text-balance">Coach</h1>
        <TabsList>
          <TabsTrigger value="ask">Ask</TabsTrigger>
          <TabsTrigger value="data">Raw data</TabsTrigger>
        </TabsList>
      </div>
      <TabsContent
        value="ask"
        forceMount
        className="relative min-h-0 flex-1 data-[state=inactive]:hidden"
      >
        <Coach />
      </TabsContent>
      <TabsContent value="data" className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-6xl px-4 py-4 sm:px-6 lg:px-8">
          <p className="mb-4 max-w-prose text-muted-foreground">
            Every table in the database, read-only, newest first, up to 500
            rows each.
          </p>
          <DataTables tables={STORED_TABLES} />
        </div>
      </TabsContent>
    </Tabs>
  );
}
