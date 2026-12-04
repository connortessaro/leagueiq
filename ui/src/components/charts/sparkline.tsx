"use client";

import { useState } from "react";
import { nearestIndex, scaleLinear } from "@/lib/chart";

export type SparkPoint = { label: string; value: number; text: string };

const WIDTH = 120;
const HEIGHT = 36;
const PAD = 6;

export function Sparkline({ points, label }: { points: SparkPoint[]; label: string }) {
  const [active, setActive] = useState<number | null>(null);
  if (points.length === 0) return null;

  const values = points.map((point) => point.value);
  const x = scaleLinear([0, Math.max(points.length - 1, 1)], [PAD, WIDTH - PAD]);
  const y = scaleLinear([Math.min(...values), Math.max(...values)], [HEIGHT - PAD, PAD]);
  const xs = points.map((_, i) => (points.length === 1 ? WIDTH / 2 : x(i)));
  const path = points.map((point, i) => `${i === 0 ? "M" : "L"}${xs[i]},${y(point.value)}`).join(" ");
  const shown = active ?? points.length - 1;
  const summary = `${label}, oldest to newest: ${points.map((point) => `${point.label} ${point.text}`).join(", ")}`;

  return (
    <div className="flex flex-col items-end gap-1">
      <svg
        width={WIDTH}
        height={HEIGHT}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={summary}
        className="overflow-visible"
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          setActive(nearestIndex(xs, ((event.clientX - box.left) / box.width) * WIDTH));
        }}
        onPointerLeave={() => setActive(null)}
      >
        <path
          d={path}
          fill="none"
          stroke="var(--muted-foreground)"
          strokeWidth={2}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle
          cx={xs[shown]}
          cy={y(points[shown].value)}
          r={4}
          fill="var(--chart-1)"
          stroke="var(--card)"
          strokeWidth={2}
        />
      </svg>
      <p aria-hidden="true" className="h-4 text-xs text-muted-foreground tabular-nums">
        {active === null ? "" : `${points[active].text} · ${points[active].label}`}
      </p>
    </div>
  );
}
