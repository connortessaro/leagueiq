import type { Metadata } from "next";
import { connection } from "next/server";
import { GameLink } from "@/components/game-link";
import { DrillBadge } from "@/components/status-badges";
import { drillRecords, recordText } from "@/lib/drill-record";
import { dateText } from "@/lib/format";
import { drillHistory } from "@/lib/queries";

export const metadata: Metadata = { title: "Drills" };

export default async function DrillsPage() {
  await connection();
  const records = drillRecords(drillHistory());

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <h1 className="text-2xl font-semibold text-balance">Drills</h1>
      <p className="mt-1 max-w-prose text-muted-foreground">
        The coach sets one drill after each reviewed game and grades it in the
        next one. Off-role games and games without a timeline are not graded.
      </p>
      {records.length === 0 ? (
        <p className="mt-6 text-muted-foreground">No drills yet.</p>
      ) : (
        <ol role="list" className="mt-6 grid gap-3">
          {records.map((record) => {
            const first = record.drills[record.drills.length - 1];
            return (
              <li key={record.latest.id}>
                <article className="@container rounded-xl border bg-card p-4">
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <DrillBadge status={record.latest.status} />
                    <h2 className="text-lg font-semibold text-balance">
                      {record.ruleName}
                    </h2>
                    {first.created_at !== null && (
                      <p className="text-sm text-muted-foreground @md:ml-auto">
                        Set{" "}
                        <time
                          dateTime={new Date(
                            first.created_at * 1000,
                          ).toISOString()}
                        >
                          {dateText(first.created_at * 1000)}
                        </time>
                      </p>
                    )}
                  </div>
                  <p className="mt-2 max-w-prose text-pretty text-muted-foreground">
                    {record.latest.text}
                  </p>
                  <p className="mt-2 font-medium">{recordText(record)}</p>
                  <div className="mt-3 flex flex-col gap-1 text-sm">
                    <GameLink
                      prefix="Set in"
                      matchId={first.match_id}
                      champion={first.source_champion}
                      win={first.source_win}
                      date={first.source_date}
                    />
                    <ul role="list" className="grid gap-1">
                      {record.drills.map((drill) => (
                        <li
                          key={drill.id}
                          className="flex flex-wrap items-center gap-2"
                        >
                          {drill.checked_match_id ? (
                            <>
                              <DrillBadge status={drill.status} />
                              <GameLink
                                prefix="Graded in"
                                matchId={drill.checked_match_id}
                                champion={drill.checked_champion}
                                win={drill.checked_win}
                                date={drill.checked_date}
                              />
                            </>
                          ) : (
                            <span className="inline-flex min-h-6 items-center text-muted-foreground">
                              Not graded yet
                            </span>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                </article>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
