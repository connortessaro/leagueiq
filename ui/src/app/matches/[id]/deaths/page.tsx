import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { cn } from "cn";
import {
  DeathStepper,
  type StepperDeath,
} from "@/components/death-review/death-stepper";
import {
  DeathCross,
  type MapLabel,
  Minimap,
} from "@/components/death-review/minimap";
import { ResultBadge } from "@/components/status-badges";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { betterPlay } from "@/lib/better-play";
import { stepText } from "@/lib/better-play-text";
import { gameClock } from "@/lib/chart";
import { PATTERNS, deathFacts, deathView, patternCounts } from "@/lib/deaths";
import {
  dateText,
  kdaText,
  matchResult,
  percentText,
  resultText,
} from "@/lib/format";
import { PHASES, phaseAt } from "@/lib/phases";
import { type Match, deathReview } from "@/lib/queries";

const PAGE = "mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8";

const LINK =
  "inline-flex min-h-6 items-center text-primary underline-offset-4 hover:underline pointer-coarse:min-h-11";

const PHASE_STROKE = ["stroke-chart-1", "stroke-chart-2", "stroke-chart-3"];
const PHASE_BORDER = ["border-chart-1", "border-chart-2", "border-chart-3"];

function matchLabel(match: Match) {
  return `${match.champion_name} ${resultText(match.result).toLowerCase()}`;
}

function gameName(match: Match) {
  const outcome =
    matchResult(match.win) === "victory"
      ? "win"
      : matchResult(match.win) === "defeat"
        ? "loss"
        : "game";
  return `${kdaText(match.kills, match.deaths, match.assists)} ${match.champion_name} ${outcome}`;
}

export async function generateMetadata(
  props: PageProps<"/matches/[id]/deaths">,
): Promise<Metadata> {
  await connection();
  const { id } = await props.params;
  const review = deathReview(id);
  if (review === null) return { title: "Match not found" };
  return { title: `Deaths, ${matchLabel(review.match)}` };
}

export default async function DeathsPage(
  props: PageProps<"/matches/[id]/deaths">,
) {
  await connection();
  const { id } = await props.params;
  const review = deathReview(id);
  if (review === null) notFound();

  const { match, timeline, habit } = review;
  const stepperDeaths: StepperDeath[] =
    timeline === null
      ? []
      : timeline.deaths.map((death) => {
          const view = deathView(
            death,
            timeline.frames,
            timeline.participants,
            timeline.me,
          );
          const play = betterPlay(death, view, timeline);
          return {
            view,
            facts: deathFacts(view),
            diedAt: gameClock(view.timestamp / 1000),
            mapAt: gameClock(view.beforeMinute * 60),
            play,
            playSteps: play.steps.map(stepText),
          };
        });
  const views = stepperDeaths.map((death) => death.view);
  const counts = patternCounts(views.map((view) => view.diagnosis.pattern));
  const stripLabels: MapLabel[] = views.map((view, index) => ({
    key: `death-${index}`,
    point: view.deathPoint,
    text: String(index + 1),
    tone: "plain",
  }));
  const stripSummary = `All ${views.length} deaths on the map. ${stepperDeaths
    .map(
      (death, index) =>
        `${index + 1} at ${death.diedAt} in the ${death.view.diagnosis.region}.`,
    )
    .join(" ")}`;

  return (
    <div className={PAGE}>
      <nav aria-label="Breadcrumbs" className="text-sm text-muted-foreground">
        <ol className="flex flex-wrap items-center">
          <li>
            <Link
              href="/matches"
              className={cn(
                LINK,
                "text-muted-foreground hover:text-foreground",
              )}
            >
              Matches
            </Link>
          </li>
          <li className="min-w-0 before:mx-2 before:content-['/'_/_'']">
            <Link
              href={`/matches/${match.match_id}`}
              className={cn(
                LINK,
                "text-muted-foreground hover:text-foreground",
              )}
            >
              {matchLabel(match)}
            </Link>
          </li>
          <li className="min-w-0 before:mx-2 before:content-['/'_/_'']">
            <Link
              href={`/matches/${match.match_id}/deaths`}
              aria-current="page"
              className={cn(LINK, "text-foreground")}
            >
              Deaths
            </Link>
          </li>
        </ol>
      </nav>

      <header className="mt-3">
        <div className="flex flex-wrap items-center gap-3">
          <ResultBadge result={match.result} />
          <h1 className="text-2xl font-semibold text-balance">
            {`Review your ${match.deaths} ${match.deaths === 1 ? "death" : "deaths"}`}
          </h1>
        </div>
        <p className="mt-1 text-muted-foreground">
          {match.champion_name},{" "}
          {kdaText(match.kills, match.deaths, match.assists)},{" "}
          <time dateTime={new Date(match.match_date).toISOString()}>
            {dateText(match.match_date)}
          </time>
        </p>
      </header>

      {timeline === null ? (
        <p className="mt-6 max-w-prose text-pretty">
          No Riot timeline for this game.{" "}
          <span className="text-muted-foreground">
            {match.match_id.startsWith("LIVE_")
              ? "This game was only seen by the live watcher, so there are no map positions to show."
              : "Run scripts/backfill_timelines.py to fetch it from Riot."}
          </span>
        </p>
      ) : views.length === 0 ? (
        <p className="mt-6 max-w-prose text-pretty">
          You did not die in this game.
        </p>
      ) : (
        <>
          <div className="mt-6 grid gap-6 md:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
            <section aria-labelledby="all-deaths" className="min-w-0">
              <h2
                id="all-deaths"
                className="text-xl font-semibold text-balance"
              >
                Every death on the map
              </h2>
              <figure className="mt-3 flex flex-col gap-2">
                <Minimap summary={stripSummary} labels={stripLabels}>
                  {views.map((view, index) => (
                    <DeathCross
                      key={index}
                      point={view.deathPoint}
                      className={
                        PHASE_STROKE[
                          PHASES.indexOf(phaseAt(view.timestamp / 1000))
                        ]
                      }
                    />
                  ))}
                </Minimap>
                <figcaption className="text-sm text-muted-foreground">
                  Each cross is a death, numbered in order.
                </figcaption>
                <ul
                  role="list"
                  className="flex flex-wrap gap-x-4 gap-y-1 text-sm"
                >
                  {PHASES.map((phase, index) => (
                    <li
                      key={phase.name}
                      className="inline-flex items-center gap-2"
                    >
                      <span
                        aria-hidden="true"
                        className={cn(
                          "inline-block h-0 w-4 border-t-2",
                          PHASE_BORDER[index],
                        )}
                      />
                      {phase.name}
                    </li>
                  ))}
                </ul>
              </figure>
            </section>

            <div className="flex min-w-0 flex-col gap-4">
              <Card>
                <CardHeader>
                  <CardTitle>
                    <h2>What killed you</h2>
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <ul role="list" className="grid gap-2">
                    {counts.map(({ pattern, count }) => (
                      <li key={pattern} className="text-base">
                        <span className="stat-number text-xl">
                          {count} of {views.length}
                        </span>
                        <span className="text-muted-foreground">: </span>
                        {PATTERNS[pattern].name.toLowerCase()}
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>

              {habit.thisGame !== null && (
                <Card>
                  <CardHeader>
                    <CardTitle>
                      <h2>Time near a teammate after laning</h2>
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="flex flex-col gap-2">
                    <p className="text-base text-pretty">
                      This game:{" "}
                      <span className="stat-number text-3xl">
                        {percentText(habit.thisGame)}
                      </span>{" "}
                      of minutes.
                    </p>
                    {habit.best && (
                      <p className="text-base text-pretty">
                        Your{" "}
                        <Link
                          href={`/matches/${habit.best.match.match_id}`}
                          className={LINK}
                        >
                          {gameName(habit.best.match)}
                        </Link>
                        :{" "}
                        <span className="stat-number text-3xl">
                          {percentText(habit.best.share)}
                        </span>
                        .
                      </p>
                    )}
                    <p className="text-sm text-muted-foreground text-pretty">
                      Near means within about one screen.
                      {habit.best &&
                        " That game is your game of 25 minutes or more where you stayed closest to your team."}
                    </p>
                  </CardContent>
                </Card>
              )}
            </div>
          </div>

          <section aria-labelledby="step-through" className="mt-8">
            <h2
              id="step-through"
              className="text-xl font-semibold text-balance"
            >
              One death at a time
            </h2>
            <p className="mt-1 max-w-prose text-sm text-muted-foreground text-pretty">
              Positions are recorded once a minute, so distances are about
              right, not exact. The kill spot, the killer and the assists are
              exact.
            </p>
            <div className="mt-3 rounded-xl border bg-card p-4">
              <DeathStepper deaths={stepperDeaths} />
            </div>
          </section>
        </>
      )}
    </div>
  );
}
