import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { cn } from "cn";
import { TimelineChart } from "@/components/charts/timeline-chart";
import { DeathReviewLink } from "@/components/death-review/death-review-link";
import { GameLink } from "@/components/game-link";
import { Meter } from "@/components/meter";
import {
  DrillBadge,
  ResultBadge,
  SeverityBadge,
} from "@/components/status-badges";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  RULE_SECTIONS,
  compactNumber,
  dateText,
  durationText,
  kdaText,
  percentText,
  resultText,
  roleText,
  ruleSection,
  signedNumber,
  wholeNumber,
} from "@/lib/format";
import { gameClock } from "@/lib/chart";
import { measureFor, rankedProblems } from "@/lib/goals";
import { phaseSummaries, worstPhase } from "@/lib/phases";
import { matchDetail } from "@/lib/queries";

const PAGE = "mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8";

const LINK =
  "inline-flex min-h-6 items-center text-primary underline-offset-4 hover:underline pointer-coarse:min-h-11";

export async function generateMetadata(
  props: PageProps<"/matches/[id]">,
): Promise<Metadata> {
  await connection();
  const { id } = await props.params;
  const detail = matchDetail(id);
  if (detail === null) return { title: "Match not found" };
  const { match } = detail;
  return {
    title: `${match.champion_name} ${resultText(match.result).toLowerCase()} ${kdaText(match.kills, match.deaths, match.assists)}`,
  };
}

export default async function MatchPage(props: PageProps<"/matches/[id]">) {
  await connection();
  const { id } = await props.params;
  const detail = matchDetail(id);
  if (detail === null) notFound();

  const { match, rules, features, review, drillsSet, drillsGraded, marks } =
    detail;
  const drillSetHere = drillsSet[0] ?? null;
  const drillGradedHere = drillsGraded[0] ?? null;
  const problems = rankedProblems(rules, drillSetHere?.rule_name ?? null);
  const fine = rules.filter((rule) => rule.severity < 3);
  const rulesBySection = Object.groupBy(rules, (rule) =>
    ruleSection(rule.rule_name),
  );
  const phases = phaseSummaries(marks);
  const worst = worstPhase(phases);
  const role = roleText(match.role);
  const label = `${match.champion_name} ${resultText(match.result).toLowerCase()}`;
  const csTotal =
    features.cs_total ??
    (match.lane_minions_killed ?? 0) + (match.jungle_minions_killed ?? 0);

  const totals = [
    {
      label: "CS",
      value: `${wholeNumber(csTotal)}`,
      rate:
        match.game_cs_per_minute === null
          ? null
          : `${match.game_cs_per_minute.toFixed(1)} per minute`,
    },
    {
      label: "Gold",
      value:
        match.gold_earned === null ? null : compactNumber(match.gold_earned),
      rate:
        features.gold_per_min === undefined
          ? null
          : `${wholeNumber(features.gold_per_min)} per minute`,
    },
    {
      label: "Damage",
      value:
        match.total_damage_dealt_to_champions === null
          ? null
          : compactNumber(match.total_damage_dealt_to_champions),
      rate:
        features.damage_per_min === undefined
          ? null
          : `${wholeNumber(features.damage_per_min)} per minute`,
    },
    {
      label: "Vision score",
      value: match.vision_score === null ? null : String(match.vision_score),
      rate:
        features.vision_score_per_min === undefined
          ? null
          : `${features.vision_score_per_min.toFixed(2)} per minute`,
    },
    {
      label: "Kill participation",
      value:
        match.kill_participation === null
          ? null
          : percentText(match.kill_participation),
      rate: null,
    },
    {
      label: "Gold at 15 minutes",
      value:
        match.gold_diff_at_15 === null
          ? null
          : signedNumber(match.gold_diff_at_15),
      rate: "against your lane",
    },
  ];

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
              aria-current="page"
              className={cn(LINK, "text-foreground")}
            >
              {label}
            </Link>
          </li>
        </ol>
      </nav>

      <header className="mt-3 flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-3">
            <ResultBadge result={match.result} />
            <h1 className="text-2xl font-semibold text-balance">
              {match.champion_name}
            </h1>
          </div>
          <p className="mt-1 text-muted-foreground">
            {[role, durationText(match.game_duration)]
              .filter(Boolean)
              .join(", ")}
            ,{" "}
            <time dateTime={new Date(match.match_date).toISOString()}>
              {dateText(match.match_date)}
            </time>
          </p>
          <DeathReviewLink
            matchId={match.match_id}
            deaths={match.deaths}
            className="mt-1"
          />
        </div>
        <p
          className="stat-number text-4xl"
          aria-label={`${match.kills} kills, ${match.deaths} deaths, ${match.assists} assists`}
        >
          {match.kills} / {match.deaths} / {match.assists}
        </p>
      </header>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-6">
          <section aria-labelledby="cost">
            <h2 id="cost" className="text-xl font-semibold text-balance">
              What cost this game
            </h2>
            {problems.length === 0 ? (
              <p className="mt-2 text-muted-foreground">
                No rule fired at severity 3 or higher.
              </p>
            ) : (
              <ol
                role="list"
                className="mt-3 divide-y rounded-xl border bg-card"
              >
                {problems.map((rule) => {
                  const measure = measureFor(rule.rule_name, features);
                  const isDrill = rule.rule_name === drillSetHere?.rule_name;
                  return (
                    <li key={rule.rule_name} className="@container/problem p-4">
                      <div className="grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-3 gap-y-2 @xl/problem:grid-cols-[5.5rem_minmax(0,1fr)_10rem_10rem]">
                        <SeverityBadge severity={rule.severity} />
                        <div className="min-w-0">
                          <h3 className="font-medium text-balance">
                            {rule.rule_name}
                            {isDrill && (
                              <Badge
                                variant="open"
                                className="ml-2 align-middle"
                              >
                                Drill
                              </Badge>
                            )}
                          </h3>
                          <p className="text-xs text-muted-foreground">
                            {ruleSection(rule.rule_name)}
                            {measure && `, ${measure.goal.label.toLowerCase()}`}
                          </p>
                        </div>
                        <div className="col-span-2 @xl/problem:col-span-1">
                          {measure && (
                            <Meter goal={measure.goal} value={measure.value} />
                          )}
                        </div>
                        <p className="col-span-2 text-sm @xl/problem:col-span-1 @xl/problem:text-right">
                          {measure && (
                            <>
                              <span className="stat-number text-base">
                                {measure.goal.format(measure.value)}
                              </span>
                              <span className="text-muted-foreground">
                                , pass at {measure.goal.goalText}
                              </span>
                            </>
                          )}
                        </p>
                        {isDrill && drillSetHere && (
                          <div className="col-span-2 rounded-lg bg-muted p-3 @xl/problem:col-span-3 @xl/problem:col-start-2">
                            <div className="flex flex-wrap items-center gap-2">
                              <h4 className="text-xs text-muted-foreground">
                                Drill for the next game
                              </h4>
                              <DrillBadge status={drillSetHere.status} />
                            </div>
                            <p className="mt-1 max-w-prose text-pretty">
                              {drillSetHere.text}
                            </p>
                            {drillSetHere.checked_match_id && (
                              <p className="mt-1 text-sm">
                                <GameLink
                                  prefix="Graded in"
                                  matchId={drillSetHere.checked_match_id}
                                  champion={drillSetHere.checked_champion}
                                  win={drillSetHere.checked_win}
                                  date={drillSetHere.checked_date}
                                />
                              </p>
                            )}
                          </div>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ol>
            )}
          </section>

          {fine.length > 0 && (
            <section aria-labelledby="fine">
              <h2 id="fine" className="text-xl font-semibold text-balance">
                What went fine
              </h2>
              <ul role="list" className="mt-3 flex flex-wrap gap-2">
                {fine.map((rule) => {
                  const measure = measureFor(rule.rule_name, features);
                  return (
                    <li
                      key={rule.rule_name}
                      className="inline-flex min-h-7 items-center gap-2 rounded-sm border bg-card px-2 text-sm"
                    >
                      <SeverityBadge severity={rule.severity} />
                      {rule.rule_name}
                      {measure && (
                        <span className="text-muted-foreground tabular-nums">
                          {measure.goal.format(measure.value)}
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
            </section>
          )}
        </div>

        <aside
          aria-label="Review and totals"
          className="flex flex-col gap-4 lg:sticky lg:top-4 lg:self-start"
        >
          <Card>
            <CardHeader>
              <CardTitle>
                <h2>Coach review</h2>
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <p className="max-w-prose text-base leading-relaxed text-pretty">
                {review?.review ?? "No review for this game."}
              </p>
              <div className="rounded-lg bg-muted p-3">
                <h3 className="text-xs text-muted-foreground">
                  Drill graded here
                </h3>
                {drillGradedHere ? (
                  <>
                    <div className="mt-1 flex flex-wrap items-center gap-2">
                      <DrillBadge status={drillGradedHere.status} />
                      <span className="font-medium">
                        {drillGradedHere.rule_name}
                      </span>
                    </div>
                    <p className="mt-1 text-sm">
                      <GameLink
                        prefix="Set in"
                        matchId={drillGradedHere.match_id}
                        champion={drillGradedHere.source_champion}
                        win={drillGradedHere.source_win}
                        date={drillGradedHere.source_date}
                      />
                    </p>
                  </>
                ) : (
                  <p className="mt-1 text-sm text-muted-foreground">
                    No drill was graded in this game.
                  </p>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>
                <h2>Totals</h2>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-2">
                {totals.map((total) => (
                  <div
                    key={total.label}
                    className="flex flex-wrap items-baseline justify-between gap-x-3"
                  >
                    <dt className="text-muted-foreground">{total.label}</dt>
                    <dd className="text-right">
                      <span className="stat-number text-base">
                        {total.value ?? "Not recorded"}
                      </span>
                      {total.rate && (
                        <span className="ml-2 text-xs text-muted-foreground">
                          {total.rate}
                        </span>
                      )}
                    </dd>
                  </div>
                ))}
              </dl>
            </CardContent>
          </Card>
        </aside>
      </div>

      <section aria-labelledby="timeline" className="mt-8">
        <h2 id="timeline" className="text-xl font-semibold text-balance">
          Live capture
        </h2>
        <div className="mt-3 rounded-xl border bg-card p-4">
          <TimelineChart marks={marks} />
        </div>
        {phases.length > 0 && (
          <ul
            role="list"
            className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(10rem,1fr))] gap-3"
          >
            {phases.map((phase) => {
              const isWorst = phase === worst;
              return (
                <li
                  key={phase.name}
                  className={cn(
                    "rounded-xl border bg-card p-4",
                    isWorst && "border-2 border-problem",
                  )}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-medium">{phase.name}</h3>
                    {isWorst && <Badge variant="problem">Most deaths</Badge>}
                  </div>
                  <p className="text-xs text-muted-foreground tabular-nums">
                    {gameClock(phase.startSeconds)} to{" "}
                    {phase.endSeconds === null
                      ? "the end"
                      : gameClock(phase.endSeconds)}
                  </p>
                  <p className="mt-2">
                    <span className="stat-number text-3xl">{phase.deaths}</span>{" "}
                    <span className="text-sm text-muted-foreground">
                      {phase.deaths === 1 ? "death" : "deaths"}
                    </span>
                  </p>
                  <p className="text-xs text-muted-foreground tabular-nums">
                    {phase.csGained} CS, {phase.csPerMinute.toFixed(1)} per
                    minute
                  </p>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section aria-labelledby="sections" className="mt-8">
        <h2 id="sections" className="text-xl font-semibold text-balance">
          Every rule by section
        </h2>
        <div className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(16rem,1fr))] gap-3">
          {RULE_SECTIONS.filter(
            (section) => (rulesBySection[section] ?? []).length > 0,
          ).map((section) => (
            <section
              key={section}
              aria-labelledby={`section-${section}`}
              className="rounded-xl border bg-card p-4"
            >
              <h3 id={`section-${section}`} className="font-medium">
                {section}
              </h3>
              <ul role="list" className="mt-2 grid gap-2">
                {(rulesBySection[section] ?? []).map((rule) => (
                  <li
                    key={rule.rule_name}
                    className="flex items-center justify-between gap-3 text-sm"
                  >
                    <span className="min-w-0">{rule.rule_name}</span>
                    <SeverityBadge severity={rule.severity} />
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      </section>
    </div>
  );
}
