import type { ReactNode } from "react";
import { cn } from "cn";
import { type Point, type Side, mapPercent } from "@/lib/deaths";

export type MapLabel = {
  key: string;
  point: Point;
  text: string;
  tone: Side | "plain" | "ward";
};

const LABEL_TONE: Record<MapLabel["tone"], string> = {
  me: "border-primary text-foreground font-semibold",
  ally: "border-chart-1 text-foreground",
  enemy: "border-chart-3 text-foreground",
  plain: "border-border text-foreground",
  ward: "border-chart-2 text-foreground font-semibold",
};

function clamp(value: number, low: number, high: number) {
  return Math.min(high, Math.max(low, value));
}

export function Minimap({
  summary,
  labels,
  children,
}: {
  summary: string;
  labels: MapLabel[];
  children: ReactNode;
}) {
  return (
    <div className="relative aspect-square w-full overflow-hidden rounded-xl border bg-background">
      <svg
        viewBox="0 0 100 100"
        role="img"
        aria-label={summary}
        className="absolute inset-0 size-full"
      >
        <image href="/map11.png" width="100" height="100" opacity={0.5} />
        {children}
      </svg>
      <div aria-hidden="true" className="pointer-events-none absolute inset-0">
        {labels.map((label) => {
          const { left, top } = mapPercent(label.point);
          return (
            <span
              key={label.key}
              style={{
                left: `${clamp(left, 9, 91)}%`,
                top: `${clamp(top, 2, 93)}%`,
              }}
              className={cn(
                "absolute -translate-x-1/2 translate-y-2 rounded-sm border-l-2 bg-background/85 px-1 text-xs leading-4 whitespace-nowrap",
                LABEL_TONE[label.tone],
              )}
            >
              {label.text}
            </span>
          );
        })}
      </div>
    </div>
  );
}

function svgPoint(point: Point) {
  const { left, top } = mapPercent(point);
  return { cx: left, cy: top };
}

export function PlayerDot({ point, side }: { point: Point; side: Side }) {
  const { cx, cy } = svgPoint(point);
  if (side === "enemy") {
    const r = 1.9;
    return (
      <path
        d={`M ${cx} ${cy - r} L ${cx + r} ${cy} L ${cx} ${cy + r} L ${cx - r} ${cy} Z`}
        className="fill-chart-3 stroke-background"
        strokeWidth={0.5}
      />
    );
  }
  return (
    <circle
      cx={cx}
      cy={cy}
      r={side === "me" ? 2.1 : 1.6}
      className={cn(
        "stroke-background",
        side === "me" ? "fill-primary" : "fill-chart-1",
      )}
      strokeWidth={0.5}
    />
  );
}

export function DeathCross({
  point,
  className = "stroke-destructive",
}: {
  point: Point;
  className?: string;
}) {
  const { cx, cy } = svgPoint(point);
  const r = 1.8;
  return (
    <g className={className} strokeLinecap="round">
      <path
        d={`M ${cx - r} ${cy - r} L ${cx + r} ${cy + r} M ${cx + r} ${cy - r} L ${cx - r} ${cy + r}`}
        className="stroke-background"
        strokeWidth={1.6}
      />
      <path
        d={`M ${cx - r} ${cy - r} L ${cx + r} ${cy + r} M ${cx + r} ${cy - r} L ${cx - r} ${cy + r}`}
        strokeWidth={0.8}
      />
    </g>
  );
}

export function PathLine({ points }: { points: Point[] }) {
  if (points.length < 2) return null;
  const line = points
    .map((point) => {
      const { cx, cy } = svgPoint(point);
      return `${cx},${cy}`;
    })
    .join(" ");
  return (
    <polyline
      points={line}
      fill="none"
      className="stroke-primary"
      strokeWidth={0.6}
      strokeLinejoin="round"
      strokeOpacity={0.8}
    />
  );
}

export function AttackArrow({
  from,
  to,
  className = "fill-chart-3 stroke-chart-3",
}: {
  from: Point;
  to: Point;
  className?: string;
}) {
  const start = svgPoint(from);
  const end = svgPoint(to);
  const length = Math.hypot(end.cx - start.cx, end.cy - start.cy);
  if (length < 3) return null;
  const ux = (end.cx - start.cx) / length;
  const uy = (end.cy - start.cy) / length;
  const tipX = end.cx - ux * 2.4;
  const tipY = end.cy - uy * 2.4;
  const head = 1.8;
  const baseX = tipX - ux * head;
  const baseY = tipY - uy * head;
  return (
    <g className={className}>
      <line
        x1={start.cx}
        y1={start.cy}
        x2={baseX}
        y2={baseY}
        strokeWidth={0.6}
      />
      <path
        d={`M ${tipX} ${tipY} L ${baseX - uy * head * 0.6} ${baseY + ux * head * 0.6} L ${baseX + uy * head * 0.6} ${baseY - ux * head * 0.6} Z`}
        strokeWidth={0}
      />
    </g>
  );
}

export function AllyLine({ from, to }: { from: Point; to: Point }) {
  const start = svgPoint(from);
  const end = svgPoint(to);
  return (
    <line
      x1={start.cx}
      y1={start.cy}
      x2={end.cx}
      y2={end.cy}
      className="stroke-chart-1"
      strokeWidth={0.6}
      strokeDasharray="1.5 1"
    />
  );
}

export function TrackLine({ points }: { points: Point[] }) {
  if (points.length === 0) return null;
  const line = points
    .map((point) => {
      const { cx, cy } = svgPoint(point);
      return `${cx},${cy}`;
    })
    .join(" ");
  return (
    <g className="fill-chart-3 stroke-chart-3">
      {points.length > 1 && (
        <polyline
          points={line}
          fill="none"
          strokeWidth={0.5}
          strokeDasharray="1 1"
          strokeLinejoin="round"
        />
      )}
      {points.map((point, index) => {
        const { cx, cy } = svgPoint(point);
        return (
          <circle
            key={index}
            cx={cx}
            cy={cy}
            r={0.9}
            className="stroke-background"
            strokeWidth={0.3}
          />
        );
      })}
    </g>
  );
}

const WARD_VISION_UNITS = 900;

export function WardMark({ point }: { point: Point }) {
  const { cx, cy } = svgPoint(point);
  const edge = svgPoint({ x: point.x + WARD_VISION_UNITS, y: point.y });
  const r = 1.6;
  return (
    <g className="fill-chart-2 stroke-chart-2">
      <circle
        cx={cx}
        cy={cy}
        r={edge.cx - cx}
        fillOpacity={0.15}
        strokeWidth={0.4}
        strokeDasharray="1 0.8"
      />
      <path
        d={`M ${cx} ${cy - r * 1.4} L ${cx + r} ${cy} L ${cx} ${cy + r * 1.4} L ${cx - r} ${cy} Z`}
        className="stroke-background"
        strokeWidth={0.4}
      />
    </g>
  );
}
