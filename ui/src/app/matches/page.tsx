import type { Metadata } from "next";
import { connection } from "next/server";
import { MatchList } from "@/components/match-list";
import { recentMatches } from "@/lib/queries";

export const metadata: Metadata = { title: "Matches" };

export default async function MatchesPage() {
  await connection();
  const matches = recentMatches(50);

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <h1 className="text-2xl font-semibold text-balance">Matches</h1>
      <p className="mt-1 text-muted-foreground">
        {matches.length === 0
          ? "No games stored yet."
          : `Your last ${matches.length} ${matches.length === 1 ? "game" : "games"}, newest first.`}
      </p>
      {matches.length > 0 && (
        <div className="mt-6">
          <MatchList matches={matches} headingLevel="h2" />
        </div>
      )}
    </div>
  );
}
