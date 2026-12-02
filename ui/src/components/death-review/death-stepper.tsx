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
} from "@/components/death-review/minimap";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
};

type Answer = PatternId | "skipped";

const TAP = "pointer-coarse:min-h-11";

function midpoint(a: { x: number; y: number }, b: { x: number; y: number }) {
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
}

function mapSummary(death: StepperDeath, revealed: boolean): string {
  const { view } = death;
  const placeOf = (side: string) =>
    view.players
      .filter((p) => p.side === side)
      .map((p) => `${p.championName} in the ${mapRegion(p.point)}`)
      .join(", ");
  const me = view.players.find((p) => p.side === "me");
  const before = [
    `Map at ${death.mapAt}.`,
    me ? `You are in the ${mapRegion(me.point)}.` : "",
    `Teammates: ${placeOf("ally") || "none recorded"}.`,
    `Enemies: ${placeOf("enemy") || "none recorded"}.`,
  ];
  return [...before, ...(revealed ? [death.facts] : [])]
    .filter(Boolean)
    .join(" ");
}

function mapLabels(death: StepperDeath, revealed: boolean): MapLabel[] {
  const { view } = death;
  const labels: MapLabel[] = view.players.map((p) => ({
    key: `player-${p.participantId}`,
    point: p.point,
    text: p.side === "me" ? `${p.championName} (you)` : p.championName,
    tone: p.side,
  }));
  if (!revealed) return labels;
  labels.push({
    key: "death",
    point: view.deathPoint,
    text: `Died ${death.diedAt}`,
    tone: "plain",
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
  const focusResult = useRef(false);
  const questionId = useId();
  const toggleId = useId();

  const death = deaths[index];
  const { view } = death;
  const answer = answers[index];
  const revealed = !guessFirst || answer !== undefined;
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
          <Minimap
            summary={mapSummary(death, revealed)}
            labels={mapLabels(death, revealed)}
          >
            <PathLine points={view.path} />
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
            {view.players.map((player) => (
              <PlayerDot
                key={player.participantId}
                point={player.point}
                side={player.side}
              />
            ))}
            {revealed && <DeathCross point={view.deathPoint} />}
          </Minimap>
          <figcaption className="text-sm text-muted-foreground">
            {revealed
              ? `Players at ${death.mapAt}, about a minute before. Orange arrows run from the enemies who got the kill. The dashed line runs to your nearest teammate.`
              : `Players at ${death.mapAt}, about a minute before you died. The parchment line is your path over the 3 minutes before.`}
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
              <p className="max-w-prose text-base text-pretty">{death.facts}</p>
              <div className="rounded-lg bg-muted p-3">
                <h4 className="text-xs text-muted-foreground">
                  What to do instead
                </h4>
                <p className="mt-1 max-w-prose text-base text-pretty">
                  {pattern.rule}
                </p>
              </div>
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
