export type MatchResult = "victory" | "defeat" | "unknown";
export type SeverityLevel = "good" | "watch" | "problem";
export type DrillStatus =
  "open" | "accomplished" | "not_accomplished" | "unknown";
export type RuleSection =
  | "Early Game"
  | "Economy"
  | "Objectives"
  | "Combat"
  | "Survival"
  | "Vision"
  | "Other";

export const RULE_SECTIONS: RuleSection[] = [
  "Early Game",
  "Economy",
  "Objectives",
  "Combat",
  "Survival",
  "Vision",
  "Other",
];

const CAPTURE_WINDOW_MS = 5 * 60 * 1000;

export function matchResult(
  win: number | boolean | null | undefined,
): MatchResult {
  if (win === null || win === undefined) return "unknown";
  return win ? "victory" : "defeat";
}

export function kdaText(
  kills: number,
  deaths: number,
  assists: number,
): string {
  return `${kills}/${deaths}/${assists}`;
}

export function durationText(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const rest = Math.floor(seconds % 60);
  return `${minutes}:${String(rest).padStart(2, "0")}`;
}

export function deathsPer10(
  deaths: number,
  durationSeconds: number,
): number | null {
  if (!durationSeconds) return null;
  return (deaths * 10) / (durationSeconds / 60);
}

export function severityLevel(severity: number): SeverityLevel {
  if (severity >= 4) return "problem";
  if (severity === 3) return "watch";
  return "good";
}

export function ruleSection(ruleName: string): RuleSection {
  const name = ruleName.toLowerCase();
  if (name.includes("early") || name.includes("cs") || name.includes("xp"))
    return "Early Game";
  if (name.includes("gold") || name.includes("income")) return "Economy";
  if (
    ["dragon", "baron", "herald", "structure"].some((word) =>
      name.includes(word),
    )
  ) {
    return "Objectives";
  }
  if (name.includes("damage") || name.includes("kill")) return "Combat";
  if (name.includes("vision")) return "Vision";
  if (name.includes("deaths")) return "Survival";
  return "Other";
}

export function drillStatus(status: string): DrillStatus {
  if (
    status === "open" ||
    status === "accomplished" ||
    status === "not_accomplished"
  ) {
    return status;
  }
  return "unknown";
}

export function gameStartMs(
  matchId: string,
  matchDate: number,
  durationSeconds: number,
): number {
  if (matchId.startsWith("LIVE_")) return matchDate - durationSeconds * 1000;
  return matchDate;
}

export function findCaptureSession(
  sessionKeys: number[],
  gameStart: number,
): number | null {
  const close = sessionKeys
    .map((key) => ({ key, distance: Math.abs(key - gameStart) }))
    .filter((candidate) => candidate.distance <= CAPTURE_WINDOW_MS)
    .sort((a, b) => a.distance - b.distance);
  return close.length > 0 ? close[0].key : null;
}

const RELATIVE = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
const RELATIVE_STEPS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["day", 86_400_000],
  ["hour", 3_600_000],
  ["minute", 60_000],
];

export function dateText(epochMs: number, timeZone?: string): string {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  }).format(epochMs);
}

export function relativeText(epochMs: number, nowMs: number): string {
  const elapsed = epochMs - nowMs;
  for (const [unit, size] of RELATIVE_STEPS) {
    if (Math.abs(elapsed) >= size) return RELATIVE.format(Math.round(elapsed / size), unit);
  }
  return "now";
}
