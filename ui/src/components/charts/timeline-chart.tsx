"use client";

import { useEffect, useId, useRef, useState } from "react";
import {
  deathMoments,
  gameClock,
  nearestIndex,
  niceTicks,
  scaleLinear,
  timelineFacts,
} from "@/lib/chart";

export type TimelineMark = {
  game_time: number;
  cs: number;
  level: number;
  kills: number;
  deaths: number;
  assists: number;
};

const HEIGHT = 240;
const MARGIN = { top: 16, right: 16, bottom: 28, left: 40 };

function readout(mark: TimelineMark) {
  return `${gameClock(mark.game_time)}, ${mark.cs} CS, level ${mark.level}, ${mark.kills}/${mark.deaths}/${mark.assists}`;
}

export function TimelineChart({ marks }: { marks: TimelineMark[] }) {
  const frame = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState<number | null>(null);
  const [active, setActive] = useState<number | null>(null);
  const sliderId = useId();
  const captionId = useId();
  const tableId = useId();

  useEffect(() => {
    const element = frame.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const facts = timelineFacts(marks);
  if (!facts) {
    return <p className="text-sm text-muted-foreground">No live capture for this game.</p>;
  }

  const summary = `Creep score over ${facts.minutes} minutes, ending at ${facts.finalCs} CS. ${
    facts.deaths === 0 ? "No deaths." : `${facts.deaths} deaths, at minutes ${facts.deathMinutes.join(", ")}.`
  }`;
  const last = marks.length - 1;
  const shown = active ?? last;

  let chart = null;
  if (width !== null) {
    const xTicks = niceTicks(marks[last].game_time / 60, width < 480 ? 4 : 8);
    const yTicks = niceTicks(Math.max(...marks.map((mark) => mark.cs)), 4);
    const x = scaleLinear([0, xTicks[xTicks.length - 1]], [MARGIN.left, width - MARGIN.right]);
    const y = scaleLinear([0, yTicks[yTicks.length - 1]], [HEIGHT - MARGIN.bottom, MARGIN.top]);
    const xs = marks.map((mark) => x(mark.game_time / 60));
    const line = marks.map((mark, i) => `${i === 0 ? "M" : "L"}${xs[i]},${y(mark.cs)}`).join(" ");
    const area = `${line} L${xs[last]},${y(0)} L${xs[0]},${y(0)} Z`;

    chart = (
      <svg
        width={width}
        height={HEIGHT}
        role="img"
        aria-label={summary}
        className="block"
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          setActive(nearestIndex(xs, event.clientX - box.left));
        }}
        onPointerLeave={() => setActive(null)}
      >
        {yTicks.map((tick) => (
          <g key={`y${tick}`}>
            <line
              x1={MARGIN.left}
              x2={width - MARGIN.right}
              y1={y(tick)}
              y2={y(tick)}
              stroke="var(--border)"
              strokeWidth={1}
            />
            <text
              x={MARGIN.left - 8}
              y={y(tick)}
              dy="0.32em"
              textAnchor="end"
              className="fill-muted-foreground text-xs tabular-nums"
            >
              {tick}
            </text>
          </g>
        ))}
        {xTicks.map((tick) => (
          <text
            key={`x${tick}`}
            x={x(tick)}
            y={HEIGHT - 8}
            textAnchor="middle"
            className="fill-muted-foreground text-xs tabular-nums"
          >
            {tick}:00
          </text>
        ))}
        <path d={area} fill="var(--chart-1)" fillOpacity={0.1} />
        <path
          d={line}
          fill="none"
          stroke="var(--chart-1)"
          strokeWidth={2}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {deathMoments(marks).map(({ mark, count }) => (
          <g key={`d${mark.game_time}`}>
            <circle
              cx={x(mark.game_time / 60)}
              cy={y(mark.cs)}
              r={count > 1 ? 6 : 4}
              fill="var(--destructive)"
              stroke="var(--card)"
              strokeWidth={2}
            />
            {count > 1 && (
              <text
                x={x(mark.game_time / 60)}
                y={y(mark.cs) - 10}
                textAnchor="middle"
                className="fill-foreground text-xs tabular-nums"
              >
                ×{count}
              </text>
            )}
          </g>
        ))}
        <line
          x1={xs[shown]}
          x2={xs[shown]}
          y1={MARGIN.top}
          y2={HEIGHT - MARGIN.bottom}
          stroke="var(--muted-foreground)"
          strokeWidth={1}
          opacity={active === null ? 0 : 1}
        />
      </svg>
    );
  }

  return (
    <figure className="space-y-3" aria-labelledby={captionId}>
      <figcaption id={captionId} className="text-sm font-medium">
        Creep score through the game
      </figcaption>
      <div ref={frame} className="relative min-w-0">
        {chart ?? <div style={{ height: HEIGHT }} aria-hidden="true" />}
        <p aria-hidden="true" className="h-5 text-xs text-muted-foreground tabular-nums">
          {active === null ? "" : readout(marks[active])}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <label htmlFor={sliderId} className="text-muted-foreground">
          Game time
        </label>
        <input
          id={sliderId}
          type="range"
          min={0}
          max={last}
          step={1}
          value={shown}
          onChange={(event) => setActive(Number(event.target.value))}
          aria-valuetext={readout(marks[shown])}
          className="min-h-6 min-w-40 flex-1 accent-chart-1 pointer-coarse:min-h-11"
        />
        <span className="tabular-nums text-muted-foreground">{gameClock(marks[shown].game_time)}</span>
      </div>
      <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
        <span className="flex items-center gap-2">
          <span className="h-0.5 w-4 rounded-full bg-chart-1" aria-hidden="true" />
          Creep score
        </span>
        <span className="flex items-center gap-2">
          <span className="size-2 rounded-full bg-destructive" aria-hidden="true" />
          Death (×2 when two fell in one 30-second mark)
        </span>
      </div>
      <details className="text-sm">
        <summary className="min-h-6 cursor-pointer py-1 text-muted-foreground pointer-coarse:min-h-11">Show as table</summary>
        <div
          role="region"
          aria-labelledby={tableId}
          tabIndex={0}
          className="mt-2 max-h-[min(60dvh,32rem)] overflow-auto overscroll-contain rounded-md border"
        >
          <table className="w-full border-separate border-spacing-0 text-left tabular-nums">
            <caption id={tableId} className="sr-only">
              Creep score, level and K/D/A every 30 seconds
            </caption>
            <thead className="sticky top-0 bg-card">
              <tr>
                {["Time", "CS", "Level", "K/D/A"].map((heading) => (
                  <th key={heading} scope="col" className="border-b p-2 font-medium">
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {marks.map((mark) => (
                <tr key={mark.game_time}>
                  <th scope="row" className="border-b p-2 font-normal">
                    {gameClock(mark.game_time)}
                  </th>
                  <td className="border-b p-2">{mark.cs}</td>
                  <td className="border-b p-2">{mark.level}</td>
                  <td className="border-b p-2">
                    {mark.kills}/{mark.deaths}/{mark.assists}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
