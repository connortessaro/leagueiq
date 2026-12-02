import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { type SparkPoint, Sparkline } from "@/components/charts/sparkline";
import { DeathReviewLink } from "@/components/death-review/death-review-link";
import { GameLink } from "@/components/game-link";
import { MatchList } from "@/components/match-list";
import { Meter, goalWord } from "@/components/meter";
import { SeverityBadge } from "@/components/status-badges";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { requestTimeMs } from "@/lib/clock";
import {
  compactNumber,
  dateText,
  deathsPer10,
  durationText,
  gameStartMs,
  kdaRatio,
  percentText,
  relativeText,
  resultText,
  roleText,
  signedNumber,
  wholeNumber,
} from "@/lib/format";
import { goalForRule, measureFor, rankedProblems } from "@/lib/goals";
import {
  type TrendPoint,
  latestReview,
  matchDetail,
  openDrill,
  recentMatches,
  trendSeries,
} from "@/lib/queries";

export const metadata: Metadata = {
  title: { absolute: "Overview · LeagueIQ" },
};

const RESULT_TEXT_COLOR = {
  victory: "text-victory",
  defeat: "text-defeat",
  unknown: "text-unknown",
};

const PAGE = "mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8";

type HeroStat = { label: string; value: string | null; detail: string | null };

function fixed(
  value: number | null | undefined,
  digits: number,
): string | null {
  return value === null || value === undefined ? null : value.toFixed(digits);
}

function trendPoints(
  points: TrendPoint[],
  pick: (point: TrendPoint) => number | null,
  digits: number,
): SparkPoint[] {
  return points.flatMap((point) => {
    const value = pick(point);
    if (value === null) return [];
    return [
      {
        label: `${point.champion_name} ${resultText(point.result).toLowerCase()}, ${dateText(point.match_date)}`,
        value,
        text: value.toFixed(digits),
      },
    ];
  });
}

export default async function OverviewPage() {
  await connection();
  const matches = recentMatches(10);
  const last = matches[0];

  if (last === undefined) {
    return (
      <div className={PAGE}>
        <h1 className="text-2xl font-semibold text-balance">Overview</h1>
        <p className="mt-2 max-w-prose text-muted-foreground">
          No games stored yet. Your last game shows up here once the watcher
          saves it.
        </p>
      </div>
    );
  }

  const detail = matchDetail(last.match_id);
  const rules = detail?.rules ?? [];
  const features = detail?.features ?? {};
  const drill = openDrill();
  const review = latestReview();
  const trend = trendSeries(10);
  const now = requestTimeMs();

  const problems = rankedProblems(rules, drill?.rule_name ?? null);
  const biggest = problems[0] ?? null;
  const biggestMeasure = biggest
    ? measureFor(biggest.rule_name, features)
    : null;
  const drillGoal = drill ? goalForRule(drill.rule_name) : null;
  const drillMeasure = drill ? measureFor(drill.rule_name, features) : null;
  const endedAt =
    gameStartMs(last.match_id, last.match_date, last.game_duration) +
    last.game_duration * 1000;
  const role = roleText(last.role);
  const csTotal =
    features.cs_total ??
    (last.lane_minions_killed ?? 0) + (last.jungle_minions_killed ?? 0);
  const deathsPerTen = deathsPer10(last.deaths, last.game_duration);

  const stats: HeroStat[] = [
    {
      label: "CS per minute",
      value: fixed(last.game_cs_per_minute, 1),
      detail: `${wholeNumber(csTotal)} CS`,
    },
    {
      label: "Gold at 15 minutes",
      value:
        last.gold_diff_at_15 === null
          ? null
          : signedNumber(last.gold_diff_at_15),
      detail: "against your lane",
    },
    {
      label: "Damage per minute",
      value:
        features.damage_per_min === undefined
          ? null
          : wholeNumber(features.damage_per_min),
      detail:
        last.total_damage_dealt_to_champions === null
          ? null
          : `${compactNumber(last.total_damage_dealt_to_champions)} total`,
    },
    {
      label: "Vision per minute",
      value: fixed(features.vision_score_per_min, 2),
      detail:
        last.vision_score === null ? null : `${last.vision_score} vision score`,
    },
    {
      label: "Kill participation",
      value:
        last.kill_participation === null
          ? null
          : percentText(last.kill_participation),
      detail: "of team kills",
    },
    {
      label: "Deaths per 10 minutes",
      value: fixed(deathsPerTen, 1),
      detail: `${last.deaths} deaths`,
    },
  ];

  const trends = [
    {
      label: "Deaths per 10 minutes",
      hint: "Lower is better",
      points: trendPoints(trend, (point) => point.deaths_per_10, 1),
    },
    {
      label: "CS per minute",
      hint: "Higher is better",
      points: trendPoints(trend, (point) => point.cs_per_min, 1),
    },
  ];

  return (
    <div className={PAGE}>
      <h1 className="sr-only">Overview</h1>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-start-3 lg:row-start-1 lg:self-start">
          <CardHeader className="grid-cols-[1fr_auto]">
            <CardTitle>
              <h2>Drill for next game</h2>
            </CardTitle>
            {drill && <Badge variant="open">Open</Badge>}
          </CardHeader>
          {drill ? (
            <CardContent className="flex flex-1 flex-col gap-3">
              <p className="text-lg font-semibold text-balance">
                {drill.rule_name}
              </p>
              <p className="max-w-prose text-base text-pretty text-muted-foreground">
                {drill.text}
              </p>
              {drillGoal && (
                <div className="rounded-lg bg-muted p-3">
                  <h3 className="text-xs text-muted-foreground">
                    To pass next game
                  </h3>
                  <p className="mt-1">
                    <span className="font-semibold">{drillGoal.goalText}</span>{" "}
                    {drillGoal.label.toLowerCase()}
                  </p>
                  {drillMeasure ? (
                    <>
                      <p className="mt-1 text-sm text-muted-foreground">
                        Last game{" "}
                        <span className="text-foreground tabular-nums">
                          {drillMeasure.goal.format(drillMeasure.value)}
                        </span>
                        , {goalWord(drillMeasure.goal, drillMeasure.value)}
                      </p>
                      <div className="mt-3">
                        <Meter
                          goal={drillMeasure.goal}
                          value={drillMeasure.value}
                        />
                      </div>
                    </>
                  ) : (
                    <p className="mt-1 text-sm text-muted-foreground">
                      Last game did not record it.
                    </p>
                  )}
                </div>
              )}
              <div className="mt-auto flex flex-col gap-1 pt-1 text-sm text-muted-foreground">
                {drill.created_at !== null && (
                  <p>
                    Set{" "}
                    <time
                      dateTime={new Date(drill.created_at * 1000).toISOString()}
                    >
                      {relativeText(drill.created_at * 1000, now)}
                    </time>
                  </p>
                )}
                <GameLink
                  prefix="Set in"
                  matchId={drill.match_id}
                  champion={drill.source_champion}
                  win={drill.source_win}
                  date={drill.source_date}
                />
              </div>
            </CardContent>
          ) : (
            <CardContent>
              <p className="text-muted-foreground">
                No open drill. The coach sets one after your next reviewed game.
              </p>
              <Link
                href="/drills"
                className="mt-2 inline-flex min-h-6 items-center text-primary underline-offset-4 hover:underline pointer-coarse:min-h-11"
              >
                Drill history
              </Link>
            </CardContent>
          )}
        </Card>

        <section
          aria-labelledby="last-game"
          className="@container/hero rounded-xl border bg-card p-4 sm:p-6 lg:col-span-2 lg:col-start-1 lg:row-start-1"
        >
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-sm text-muted-foreground">
            <h2 id="last-game" className="text-sm font-medium">
              Last game,{" "}
              <time dateTime={new Date(endedAt).toISOString()}>
                {relativeText(endedAt, now)}
              </time>
            </h2>
            <div className="flex flex-wrap items-center gap-x-4">
              <DeathReviewLink matchId={last.match_id} deaths={last.deaths} />
              <Link
                href={`/matches/${last.match_id}`}
                className="inline-flex min-h-6 items-center text-primary underline-offset-4 hover:underline pointer-coarse:min-h-11"
              >
                Match report
              </Link>
            </div>
          </div>

          <div className="mt-3 flex flex-col gap-3 @lg/hero:flex-row @lg/hero:items-end @lg/hero:justify-between">
            <div>
              <p
                className={`text-5xl font-semibold text-balance ${RESULT_TEXT_COLOR[last.result]}`}
              >
                {resultText(last.result)}
              </p>
              <p className="mt-1 text-muted-foreground">
                {[last.champion_name, role, durationText(last.game_duration)]
                  .filter(Boolean)
                  .join(", ")}
              </p>
            </div>
            <div className="@lg/hero:text-right">
              <p
                className="stat-number text-5xl"
                aria-label={`${last.kills} kills, ${last.deaths} deaths, ${last.assists} assists`}
              >
                {last.kills} / {last.deaths} / {last.assists}
              </p>
              <p className="text-sm text-muted-foreground">
                KDA ratio{" "}
                <span className="tabular-nums">
                  {kdaRatio(last.kills, last.deaths, last.assists)}
                </span>
              </p>
            </div>
          </div>

          <dl className="mt-5 grid grid-cols-2 gap-px overflow-hidden rounded-lg border bg-border @md/hero:grid-cols-3">
            {stats.map((stat) => (
              <div
                key={stat.label}
                className="flex flex-col bg-card px-3 py-2.5"
              >
                <dt className="order-1 text-xs text-muted-foreground">
                  {stat.label}
                </dt>
                <dd className="order-2 stat-number text-3xl">
                  {stat.value ?? (
                    <span className="text-base font-normal text-muted-foreground">
                      Not recorded
                    </span>
                  )}
                </dd>
                {stat.detail && (
                  <dd className="order-3 text-xs text-muted-foreground">
                    {stat.detail}
                  </dd>
                )}
              </div>
            ))}
          </dl>

          {biggest && (
            <p className="mt-5 text-pretty">
              <span className="text-muted-foreground">Biggest problem: </span>
              <span className="font-medium">{biggest.rule_name}</span>
              {biggestMeasure &&
                `, ${biggestMeasure.goal.valueText(biggestMeasure.value)}`}
            </p>
          )}

          {problems.length > 0 && (
            <div className="mt-3">
              <h3 className="text-xs text-muted-foreground">
                Problems this game
              </h3>
              <ul role="list" className="mt-2 flex flex-wrap gap-2">
                {problems.map((rule) => (
                  <li
                    key={rule.rule_name}
                    className="inline-flex min-h-7 items-center gap-2 rounded-sm border bg-background px-2 text-sm"
                  >
                    <SeverityBadge severity={rule.severity} />
                    {rule.rule_name}
                    {rule.rule_name === drill?.rule_name && (
                      <Badge variant="open">Drill</Badge>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>
              <h2>Coach review</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {review ? (
              <>
                <p className="max-w-prose text-base leading-relaxed text-pretty">
                  {review.review}
                </p>
                <p className="mt-3 text-sm text-muted-foreground">
                  Written{" "}
                  <time
                    dateTime={new Date(review.created_at * 1000).toISOString()}
                  >
                    {dateText(review.created_at * 1000)}
                  </time>
                </p>
              </>
            ) : (
              <p className="text-muted-foreground">No review yet.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>
              <h2>
                Trend over the last {trend.length}{" "}
                {trend.length === 1 ? "game" : "games"}
              </h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul role="list" className="grid gap-4">
              {trends.map((item) => (
                <li key={item.label} className="flex items-center gap-3">
                  <div className="min-w-0 flex-1">
                    <Link
                      href="/matches"
                      className="inline-flex min-h-6 items-center font-medium underline-offset-4 hover:underline pointer-coarse:min-h-11"
                    >
                      {item.label}
                    </Link>
                    <p className="text-xs text-muted-foreground">{item.hint}</p>
                  </div>
                  <Sparkline points={item.points} label={item.label} />
                  <p className="stat-number w-12 text-right text-xl">
                    {item.points.at(-1)?.text ?? ""}
                  </p>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      <section aria-labelledby="recent-games" className="mt-8">
        <div className="mb-3 flex items-baseline justify-between gap-4">
          <h2 id="recent-games" className="text-xl font-semibold text-balance">
            Recent games
          </h2>
          <Link
            href="/matches"
            className="inline-flex min-h-6 items-center text-sm text-primary underline-offset-4 hover:underline pointer-coarse:min-h-11"
          >
            All matches
          </Link>
        </div>
        <MatchList matches={matches.slice(0, 5)} headingLevel="h3" />
      </section>
    </div>
  );
}
