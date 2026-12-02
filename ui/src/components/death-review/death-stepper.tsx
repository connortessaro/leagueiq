"use client";

import { useId, useRef, useState } from "react";
import { cn } from "cn";
import {
  AllyLine,
  AttackArrow,
  DeathCross,
  type MapLabel,
  Minimap,
  PathLine,
  PlayerDot,
  TrackLine,
  WardMark,
} from "@/components/death-review/minimap";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { BetterPlay } from "@/lib/better-play";
import { gameClock } from "@/lib/chart";
import {
  type DeathView,
  PATTERNS,
  PATTERN_ORDER,
  type PatternId,
  mapRegion,
} from "@/lib/deaths";

export type StepperDeath = {
  view: DeathView;
  facts: string;
  diedAt: string;
  mapAt: string;
  play: BetterPlay;
  playSteps: string[];
};

type Answer = PatternId | "skipped";

type Tab = "better" | "happened";

const TAP = "pointer-coarse:min-h-11";

function midpoint(a: { x: number; y: number }, b: { x: number; y: number }) {
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
}

function shownPlayers(death: StepperDeath, revealed: boolean) {
  return revealed ? death.view.playersAtDeath : death.view.players;
}

function mapSummary(death: StepperDeath, revealed: boolean): string {
  const players = shownPlayers(death, revealed);
  const placeOf = (side: string) =>
    players
      .filter((p) => p.side === side)
      .map((p) => `${p.championName} in the ${mapRegion(p.point)}`)
      .join(", ");
  const me = players.find((p) => p.side === "me");
  const before = [
    revealed
      ? `Map at about ${death.diedAt}, when you died.`
      : `Map at ${death.mapAt}.`,
    me ? `You are in the ${mapRegion(me.point)}.` : "",
    `Teammates: ${placeOf("ally") || "none recorded"}.`,
    `Enemies: ${placeOf("enemy") || "none recorded"}.`,
  ];
  return [...before, ...(revealed ? [death.facts] : [])]
    .filter(Boolean)
    .join(" ");
}

function stepOf<K extends BetterPlay["steps"][number]["kind"]>(
  play: BetterPlay,
  kind: K,
) {
  return play.steps.find(
    (step): step is Extract<BetterPlay["steps"][number], { kind: K }> =>
      step.kind === kind,
  );
}

function shownTrack(points: BetterPlay["tracks"][number]["points"]) {
  return points.filter((entry) => entry.minute >= 1);
}

function betterLabels(death: StepperDeath): MapLabel[] {
  const { view, play } = death;
  const labels: MapLabel[] = [];
  const me = view.players.find((p) => p.side === "me");
  if (me) {
    labels.push({
      key: "me",
      point: me.point,
      text: `${me.championName} (you)`,
      tone: "me",
    });
  }
  for (const track of play.tracks) {
    const points = shownTrack(track.points);
    points.forEach((entry, index) => {
      const last = index === points.length - 1;
      if (!last && !track.isJungler) return;
      labels.push({
        key: `track-${track.participantId}-${entry.minute}`,
        point: entry.point,
        text: !last
          ? gameClock(entry.minute * 60)
          : track.isJungler
            ? `${track.championName} ${gameClock(entry.minute * 60)}`
            : track.championName,
        tone: "enemy",
      });
    });
  }
  const ward = stepOf(play, "ward");
  if (ward) {
    labels.push({
      key: "ward",
      point: ward.spot.point,
      text: "Ward here",
      tone: "ward",
    });
  }
  const retreat = stepOf(play, "retreat");
  if (retreat) {
    labels.push({
      key: "tower",
      point: retreat.tower.point,
      text: "Your tower",
      tone: "ally",
    });
  }
  labels.push({
    key: "death",
    point: view.deathPoint,
    text: `Died ${death.diedAt}`,
    tone: "plain",
  });
  return labels;
}

function BetterMap({ death }: { death: StepperDeath }) {
  const { view, play } = death;
  const me = view.players.find((p) => p.side === "me");
  const ward = stepOf(play, "ward");
  const retreat = stepOf(play, "retreat");
  return (
    <Minimap
      summary={`Map at ${death.mapAt}. ${death.playSteps.join(" ")}`}
      labels={betterLabels(death)}
    >
      <PathLine points={view.path} />
      {ward && <WardMark point={ward.spot.point} />}
      {play.tracks.map((track) => {
        const points = shownTrack(track.points).map((entry) => entry.point);
        const last = points.at(-1);
        const involved = view.diagnosis.enemiesInvolved.includes(
          track.participantId,
        );
        return (
          <g key={track.participantId}>
            <TrackLine points={points} />
            {involved && last && (
              <AttackArrow from={last} to={view.deathPoint} />
            )}
          </g>
        );
      })}
      {retreat && me && (
        <AttackArrow
          from={me.point}
          to={retreat.tower.point}
          className="fill-primary stroke-primary"
        />
      )}
      {me && <PlayerDot point={me.point} side="me" />}
      <DeathCross point={view.deathPoint} />
    </Minimap>
  );
}

function percent(share: number) {
  return `${Math.round(share * 100)}%`;
}

function BetterPanel({ death }: { death: StepperDeath }) {
  const { play } = death;
  const killers = play.killers
    .filter((k) => k.level !== null)
    .map((k) => `${k.championName} ${k.level}`)
    .join(", ");
  return (
    <div className="flex flex-col gap-3">
      {play.you && (
        <div>
          <h4 className="text-xs text-muted-foreground">At {death.mapAt}</h4>
          <dl className="mt-1 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 text-sm">
            <dt className="text-muted-foreground">Gold</dt>
            <dd className="tabular-nums">
              {play.you.gold.toLocaleString("en-US")}
            </dd>
            <dt className="text-muted-foreground">Health</dt>
            <dd className="tabular-nums">{percent(play.you.healthShare)}</dd>
            <dt className="text-muted-foreground">Level</dt>
            <dd className="tabular-nums">
              {play.you.level}
              {killers && (
                <span className="text-muted-foreground">
                  {" "}
                  (killers: {killers})
                </span>
              )}
            </dd>
            <dt className="text-muted-foreground">Wards, last minute</dt>
            <dd className="tabular-nums">{play.wardsInLastMinute}</dd>
            <dt className="text-muted-foreground">Control wards bought</dt>
            <dd className="tabular-nums">{play.controlWardsBought}</dd>
          </dl>
        </div>
      )}
      <div className="rounded-lg bg-muted p-3">
        <h4 className="text-xs text-muted-foreground">What to do instead</h4>
        <ol className="mt-1 flex max-w-prose list-decimal flex-col gap-2 pl-5 text-base text-pretty">
          {death.playSteps.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ol>
      </div>
      <p className="max-w-prose text-xs text-muted-foreground text-pretty">
        Riot does not record what you could see or where your wards went. Enemy
        paths join their spots at each minute mark.
      </p>
    </div>
  );
}

function mapLabels(death: StepperDeath, revealed: boolean): MapLabel[] {
  const { view } = death;
  const labels: MapLabel[] = shownPlayers(death, revealed)
    .filter((p) => !revealed || p.side !== "me")
    .map((p) => ({
      key: `player-${p.participantId}`,
      point: p.point,
      text: p.side === "me" ? `${p.championName} (you)` : p.championName,
      tone: p.side,
    }));
  if (!revealed) return labels;
  labels.push({
    key: "death",
    point: view.deathPoint,
    text: `You died ${death.diedAt}`,
    tone: "me",
  });
  if (view.nearestAlly) {
    labels.push({
      key: "ally-distance",
      point: midpoint(view.deathPoint, view.nearestAlly.point),
      text: `${(Math.round(view.nearestAlly.distance / 100) * 100).toLocaleString("en-US")} units`,
      tone: "ally",
    });
  }
  return labels;
}

export function DeathStepper({ deaths }: { deaths: StepperDeath[] }) {
  const [index, setIndex] = useState(0);
  const [guessFirst, setGuessFirst] = useState(true);
  const [answers, setAnswers] = useState<Record<number, Answer>>({});
  const [tab, setTab] = useState<Tab>("better");
  const focusResult = useRef(false);
  const questionId = useId();
  const toggleId = useId();

  const death = deaths[index];
  const { view } = death;
  const answer = answers[index];
  const revealed = !guessFirst || answer !== undefined;
  const showBetter = revealed && tab === "better";
  const atFirst = index === 0;
  const atLast = index === deaths.length - 1;
  const pattern = PATTERNS[view.diagnosis.pattern];
  const guesses = Object.entries(answers).filter(
    ([, given]) => given !== "skipped",
  );
  const right = guesses.filter(
    ([at, given]) => deaths[Number(at)].view.diagnosis.pattern === given,
  ).length;

  function choose(given: Answer) {
    focusResult.current = true;
    setAnswers((previous) => ({ ...previous, [index]: given }));
  }

  return (
    <div className="@container/stepper flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p aria-live="polite" className="text-lg font-semibold tabular-nums">
          Death {index + 1} of {deaths.length}, at {death.diedAt}
        </p>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <label
            htmlFor={toggleId}
            className={cn(
              "inline-flex min-h-6 items-center gap-2 text-sm",
              TAP,
            )}
          >
            <input
              id={toggleId}
              type="checkbox"
              checked={guessFirst}
              onChange={(event) => setGuessFirst(event.target.checked)}
              className="size-4 accent-primary"
            />
            Guess before the answer shows
          </label>
          {guesses.length > 0 && (
            <p className="text-sm text-muted-foreground tabular-nums">
              {right} of {guesses.length} guesses right
            </p>
          )}
        </div>
      </div>

      <div className="grid gap-4 @2xl/stepper:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <figure className="flex min-w-0 flex-col gap-2">
          {showBetter ? (
            <BetterMap death={death} />
          ) : (
            <Minimap
              summary={mapSummary(death, revealed)}
              labels={mapLabels(death, revealed)}
            >
              <PathLine
                points={revealed ? [...view.path, view.deathPoint] : view.path}
              />
              {revealed &&
                view.attackers.map((attacker) => (
                  <AttackArrow
                    key={attacker.participantId}
                    from={attacker.from}
                    to={view.deathPoint}
                  />
                ))}
              {revealed && view.nearestAlly && (
                <AllyLine from={view.deathPoint} to={view.nearestAlly.point} />
              )}
              {shownPlayers(death, revealed)
                .filter((player) => !revealed || player.side !== "me")
                .map((player) => (
                  <PlayerDot
                    key={player.participantId}
                    point={player.point}
                    side={player.side}
                  />
                ))}
              {revealed && <DeathCross point={view.deathPoint} />}
            </Minimap>
          )}
          <figcaption className="text-sm text-muted-foreground">
            {showBetter
              ? `You at ${death.mapAt}. Orange dots show where the enemies were at each minute before you died. The green diamond is the ward spot, and its ring is how far a ward sees.`
              : revealed
                ? `Players at about ${death.diedAt}, when you died. Riot records positions once a minute, so spots between minute marks are estimated. Orange arrows run from the enemies who got the kill. The dashed line runs to your nearest teammate.`
                : `Players at ${death.mapAt}, ${view.secondsBefore} ${view.secondsBefore === 1 ? "second" : "seconds"} before you died. The parchment line is your path over the 3 minutes before.`}
          </figcaption>
        </figure>

        <div className="flex min-w-0 flex-col gap-4">
          {revealed ? (
            <section
              aria-labelledby={`${questionId}-answer`}
              className="flex flex-col gap-3"
            >
              {answer !== undefined && answer !== "skipped" && (
                <p className="text-sm">
                  {answer === view.diagnosis.pattern ? (
                    <Badge variant="good">Right</Badge>
                  ) : (
                    <Badge variant="watch">Not quite</Badge>
                  )}{" "}
                  You guessed {PATTERNS[answer].name.toLowerCase()}.
                </p>
              )}
              <h3
                id={`${questionId}-answer`}
                tabIndex={-1}
                ref={(node) => {
                  if (node && focusResult.current) {
                    focusResult.current = false;
                    node.focus();
                  }
                }}
                className="text-xl font-semibold text-balance"
              >
                {pattern.name}
              </h3>
              <div
                role="group"
                aria-label="Map view"
                className="flex flex-wrap gap-2"
              >
                <Button
                  type="button"
                  size="sm"
                  variant={tab === "better" ? "default" : "outline"}
                  aria-pressed={tab === "better"}
                  className={TAP}
                  onClick={() => setTab("better")}
                >
                  What to do instead
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant={tab === "happened" ? "default" : "outline"}
                  aria-pressed={tab === "happened"}
                  className={TAP}
                  onClick={() => setTab("happened")}
                >
                  What happened
                </Button>
              </div>
              {tab === "better" ? (
                <BetterPanel death={death} />
              ) : (
                <>
                  <p className="max-w-prose text-base text-pretty">
                    {death.facts}
                  </p>
                  <div className="rounded-lg bg-muted p-3">
                    <h4 className="text-xs text-muted-foreground">
                      The rule to practice
                    </h4>
                    <p className="mt-1 max-w-prose text-base text-pretty">
                      {pattern.rule}
                    </p>
                  </div>
                </>
              )}
            </section>
          ) : (
            <section
              aria-labelledby={questionId}
              className="flex flex-col gap-3"
            >
              <h3
                id={questionId}
                className="text-xl font-semibold text-balance"
              >
                What went wrong?
              </h3>
              <p className="max-w-prose text-sm text-muted-foreground text-pretty">
                Look at where you are and who is near you. Pick the pattern you
                think killed you at {death.diedAt}.
              </p>
              <div
                role="group"
                aria-labelledby={questionId}
                className="grid grid-cols-[repeat(auto-fit,minmax(10rem,1fr))] gap-2"
              >
                {PATTERN_ORDER.map((id) => (
                  <Button
                    key={id}
                    type="button"
                    variant="outline"
                    className={cn("justify-start", TAP)}
                    onClick={() => choose(id)}
                  >
                    {PATTERNS[id].name}
                  </Button>
                ))}
              </div>
              <Button
                type="button"
                variant="link"
                className={cn("self-start px-0", TAP)}
                onClick={() => choose("skipped")}
              >
                Skip guessing
              </Button>
            </section>
          )}

          <div className="mt-auto flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              className={cn(TAP, "aria-disabled:opacity-50")}
              aria-disabled={atFirst}
              onClick={() => {
                if (!atFirst) setIndex(index - 1);
              }}
            >
              Previous death
            </Button>
            <Button
              type="button"
              className={cn(TAP, "aria-disabled:opacity-50")}
              aria-disabled={atLast}
              onClick={() => {
                if (!atLast) setIndex(index + 1);
              }}
            >
              Next death
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
