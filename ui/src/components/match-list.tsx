import Link from "next/link";
import { cn } from "cn";
import { ResultBadge } from "@/components/status-badges";
import { dateText, durationText, kdaText, roleText } from "@/lib/format";
import type { Match } from "@/lib/queries";

const RESULT_EDGE = {
  victory: "border-l-victory",
  defeat: "border-l-defeat",
  unknown: "border-l-unknown border-dashed",
};

export function MatchList({
  matches,
  headingLevel,
}: {
  matches: Match[];
  headingLevel: "h2" | "h3";
}) {
  const Heading = headingLevel;
  return (
    <ol role="list" className="grid gap-2">
      {matches.map((match) => {
        const role = roleText(match.role);
        return (
          <li key={match.match_id}>
            <Link
              href={`/matches/${match.match_id}`}
              className="group block rounded-xl"
            >
              <article
                className={cn(
                  "@container rounded-xl border border-l-4 bg-card px-4 py-3 transition-colors group-hover:bg-accent",
                  RESULT_EDGE[match.result],
                )}
              >
                <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 @md:grid-cols-[6.5rem_minmax(0,1fr)_auto_4rem_8rem]">
                  <div className="@max-md:col-span-2">
                    <ResultBadge result={match.result} />
                  </div>
                  <Heading className="min-w-0 truncate text-base font-medium">
                    {match.champion_name}
                    {role && (
                      <span className="ml-2 text-sm font-normal text-muted-foreground">
                        {role}
                      </span>
                    )}
                  </Heading>
                  <p className="stat-number text-lg">
                    {kdaText(match.kills, match.deaths, match.assists)}
                  </p>
                  <p className="text-sm text-muted-foreground tabular-nums @max-md:hidden">
                    {durationText(match.game_duration)}
                  </p>
                  <p className="text-sm text-muted-foreground @max-md:col-span-2 @md:text-right">
                    <time dateTime={new Date(match.match_date).toISOString()}>
                      {dateText(match.match_date)}
                    </time>
                    <span className="@md:hidden">
                      , {durationText(match.game_duration)}
                    </span>
                  </p>
                </div>
              </article>
            </Link>
          </li>
        );
      })}
    </ol>
  );
}
