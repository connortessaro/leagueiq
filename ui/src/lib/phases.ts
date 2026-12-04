import { deathMoments } from "@/lib/chart";

export type PhaseMark = { game_time: number; cs: number; deaths: number };

export type PhaseSummary = {
  name: string;
  startSeconds: number;
  endSeconds: number | null;
  deaths: number;
  csGained: number;
  csPerMinute: number;
};

export type Phase = {
  name: string;
  startSeconds: number;
  endSeconds: number | null;
};

export const PHASES: Phase[] = [
  { name: "Laning", startSeconds: 0, endSeconds: 14 * 60 },
  { name: "Mid game", startSeconds: 14 * 60, endSeconds: 25 * 60 },
  { name: "Late game", startSeconds: 25 * 60, endSeconds: null },
];

export function phaseAt(seconds: number): Phase {
  return PHASES.findLast((phase) => seconds >= phase.startSeconds) ?? PHASES[0];
}

function csAt(marks: PhaseMark[], seconds: number): number {
  let cs = 0;
  for (const mark of marks) {
    if (mark.game_time <= seconds) cs = mark.cs;
  }
  return cs;
}

export function phaseSummaries(marks: PhaseMark[]): PhaseSummary[] {
  if (marks.length === 0) return [];
  const lastSecond = marks[marks.length - 1].game_time;
  const moments = deathMoments(marks);
  return PHASES.filter((phase) => phase.startSeconds < lastSecond).map(
    (phase) => {
      const end = Math.min(phase.endSeconds ?? lastSecond, lastSecond);
      const inPhase = (seconds: number) =>
        seconds >= phase.startSeconds &&
        (phase.endSeconds === null || seconds < phase.endSeconds);
      const deaths = moments
        .filter((moment) => inPhase(moment.mark.game_time))
        .reduce((total, moment) => total + moment.count, 0);
      const csGained = csAt(marks, end) - csAt(marks, phase.startSeconds);
      const minutes = Math.max(1, (end - phase.startSeconds) / 60);
      return {
        name: phase.name,
        startSeconds: phase.startSeconds,
        endSeconds: phase.endSeconds,
        deaths,
        csGained,
        csPerMinute: csGained / minutes,
      };
    },
  );
}

export function worstPhase(phases: PhaseSummary[]): PhaseSummary | null {
  let worst: PhaseSummary | null = null;
  for (const phase of phases) {
    if (phase.deaths > 0 && (worst === null || phase.deaths > worst.deaths))
      worst = phase;
  }
  return worst;
}
