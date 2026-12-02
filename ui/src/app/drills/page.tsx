import type { Metadata } from "next";
import { connection } from "next/server";
import { GameLink } from "@/components/game-link";
import { DrillBadge } from "@/components/status-badges";
import { dateText } from "@/lib/format";
import { drillHistory } from "@/lib/queries";

export const metadata: Metadata = { title: "Drills" };

export default async function DrillsPage() {
  await connection();
  const drills = drillHistory();

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <h1 className="text-2xl font-semibold text-balance">Drills</h1>
      <p className="mt-1 max-w-prose text-muted-foreground">
        The coach sets one drill after each reviewed game and grades it in the
        next one.
      </p>
      {drills.length === 0 ? (
        <p className="mt-6 text-muted-foreground">No drills yet.</p>
      ) : (
        <ol role="list" className="mt-6 grid gap-3">
          {drills.map((drill) => (
            <li key={drill.id}>
              <article className="@container rounded-xl border bg-card p-4">
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <DrillBadge status={drill.status} />
                  <h2 className="text-lg font-semibold text-balance">
                    {drill.rule_name}
                  </h2>
                  {drill.created_at !== null && (
                    <p className="text-sm text-muted-foreground @md:ml-auto">
                      Set{" "}
                      <time
                        dateTime={new Date(
                          drill.created_at * 1000,
                        ).toISOString()}
                      >
                        {dateText(drill.created_at * 1000)}
                      </time>
                    </p>
                  )}
                </div>
                <p className="mt-2 max-w-prose text-pretty text-muted-foreground">
                  {drill.text}
                </p>
                <div className="mt-3 flex flex-col gap-x-6 text-sm @md:flex-row @md:flex-wrap">
                  <GameLink
                    prefix="Set in"
                    matchId={drill.match_id}
                    champion={drill.source_champion}
                    win={drill.source_win}
                    date={drill.source_date}
                  />
                  {drill.checked_match_id ? (
                    <GameLink
                      prefix="Graded in"
                      matchId={drill.checked_match_id}
                      champion={drill.checked_champion}
                      win={drill.checked_win}
                      date={drill.checked_date}
                    />
                  ) : (
                    <span className="inline-flex min-h-6 items-center text-muted-foreground">
                      Not graded yet
                    </span>
                  )}
                </div>
              </article>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
