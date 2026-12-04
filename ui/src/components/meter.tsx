import { cn } from "cn";
import { type PassGoal, meterPositions, passes } from "@/lib/goals";

export function goalWord(goal: PassGoal, value: number): string {
  return passes(goal, value) ? "meets the goal" : "below the goal";
}

export function Meter({ goal, value }: { goal: PassGoal; value: number }) {
  const positions = meterPositions(goal, value);
  if (positions === null) return null;
  const passing = passes(goal, value);
  return (
    <div
      role="img"
      aria-label={`${goal.label} ${goal.format(value)}, goal ${goal.goalText}, ${goalWord(goal, value)}`}
      className="relative h-2 w-full rounded-full bg-muted forced-colors:border"
    >
      <div
        className={cn(
          "absolute inset-y-0 left-0 rounded-full",
          passing ? "bg-good" : "bg-problem",
        )}
        style={{ width: `${positions.fillPercent}%` }}
      />
      <div
        className="absolute -inset-y-1 w-0.5 -translate-x-1/2 rounded-full bg-foreground"
        style={{ left: `${positions.goalPercent}%` }}
      />
    </div>
  );
}
