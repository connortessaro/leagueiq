export type DeathMark = { game_time: number; deaths: number };
export type DeathMoment<T> = { mark: T; count: number };
export type TimelineFactsMark = DeathMark & { cs: number };
export type TimelineFacts = {
  minutes: number;
  finalCs: number;
  deaths: number;
  deathMinutes: number[];
};

export function deathMoments<T extends DeathMark>(marks: T[]): DeathMoment<T>[] {
  let previous = 0;
  const moments: DeathMoment<T>[] = [];
  for (const mark of marks) {
    if (mark.deaths > previous) moments.push({ mark, count: mark.deaths - previous });
    previous = mark.deaths;
  }
  return moments;
}

export function timelineFacts(marks: TimelineFactsMark[]): TimelineFacts | null {
  if (marks.length === 0) return null;
  const final = marks[marks.length - 1];
  return {
    minutes: Math.max(1, Math.round(final.game_time / 60)),
    finalCs: final.cs,
    deaths: final.deaths,
    deathMinutes: deathMoments(marks).map((moment) => Math.round(moment.mark.game_time / 60)),
  };
}

export function gameClock(seconds: number): string {
  const whole = Math.floor(seconds);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

export function niceTicks(max: number, targetCount: number): number[] {
  if (max <= 0) return [0];
  const rough = max / targetCount;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= rough) ?? 10 * power;
  const count = Math.ceil(max / step);
  return Array.from({ length: count + 1 }, (_, i) => i * step);
}

export function scaleLinear(
  [domainStart, domainEnd]: [number, number],
  [rangeStart, rangeEnd]: [number, number],
): (value: number) => number {
  if (domainEnd === domainStart) {
    return () => (rangeStart + rangeEnd) / 2;
  }
  return (value) =>
    rangeStart + ((value - domainStart) / (domainEnd - domainStart)) * (rangeEnd - rangeStart);
}

export function nearestIndex(positions: number[], target: number): number {
  let best = 0;
  for (let i = 1; i < positions.length; i += 1) {
    if (Math.abs(positions[i] - target) < Math.abs(positions[best] - target)) best = i;
  }
  return best;
}
