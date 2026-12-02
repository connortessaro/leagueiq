import {
  PATTERN_FEATURES,
  PATTERN_ORDER,
  PATTERNS,
  type PatternId,
  TEAMMATE_NEAR_SHARE,
} from "@/lib/deaths";
import { percentText, signedNumber, wholeNumber } from "@/lib/format";

export type Features = Record<string, number>;

export type PassGoal = {
  label: string;
  goalText: string;
  goal: number;
  higherIsBetter: boolean;
  format: (value: number) => string;
  valueText: (value: number) => string;
};

export type RankableRule = { rule_name: string; severity: number };

export type Measure = { goal: PassGoal; value: number };

export type MeterPositions = { fillPercent: number; goalPercent: number };

function patternRuleNames(pattern: PatternId): string[] {
  const name = PATTERNS[pattern].name;
  return [`${name}: no deaths`, `${name}: 1 death`, `${name}: 2+ deaths`];
}

const RULE_GROUPS: Record<string, string[]> = {
  level_at_10: [
    "Poor Early Levels",
    "Decent Early Levels",
    "Good Early Levels",
  ],
  cs_at_10: ["Poor Early CS", "Decent Early CS", "Good Early CS"],
  vision_score_per_min: [
    "Excellent Vision Control",
    "Good Vision Control",
    "Average Vision Control",
    "Poor Vision Control",
    "Very Poor Vision Control",
  ],
  early_death: ["Early Death", "Early Deaths"],
  deaths_per_10_min: [
    "Few Deaths",
    "Average Deaths",
    "Many Deaths",
    "Too Many Deaths",
  ],
  gold_diff_at_15: [
    "Strong Gold Lead",
    "Slight Gold Lead",
    "Slight Gold Deficit",
    "Significant Gold Deficit",
  ],
  xp_at_10: ["Good Early XP", "Decent Early XP", "Poor Early XP"],
  gold_per_min: [
    "Excellent Gold Income",
    "Good Gold Income",
    "Average Gold Income",
    "Poor Gold Income",
  ],
  dragon_participation: [
    "Great Dragon Participation",
    "Good Dragon Participation",
    "Low Dragon Participation",
    "No Dragon Participation",
  ],
  herald_participation: ["Herald Participation", "No Herald Participation"],
  baron_participation: ["Baron Participation", "No Baron Participation"],
  structure_participation: [
    "Strong Structure Pressure",
    "No Structure Pressure",
  ],
  kill_participation: [
    "Excellent Kill Participation",
    "Good Kill Participation",
    "Average Kill Participation",
    "Poor Kill Participation",
  ],
  damage_per_min: [
    "Very High Damage Output",
    "High Damage Output",
    "Average Damage Output",
    "Below Average Damage Output",
    "Low Damage Output",
  ],
  ...Object.fromEntries(
    PATTERN_ORDER.map((pattern) => [
      PATTERN_FEATURES[pattern],
      patternRuleNames(pattern),
    ]),
  ),
  [TEAMMATE_NEAR_SHARE]: [
    "Stays near your team",
    "Sometimes away from your team",
    "Often away from your team",
  ],
};

const PATTERN_GOAL_LABELS: Record<PatternId, string> = {
  lane: "Lane deaths",
  alone: "Deaths caught alone",
  outnumbered: "Deaths outnumbered",
  teamfight: "Teamfight deaths",
  even: "Even fights lost",
};

function patternDeathGoal(pattern: PatternId): PassGoal {
  const label = PATTERN_GOAL_LABELS[pattern];
  return {
    label,
    goalText: "1 or fewer",
    goal: 2,
    higherIsBetter: false,
    format: wholeNumber,
    valueText: (value) => `${wholeNumber(value)} ${label.toLowerCase()}`,
  };
}

const oneDecimal = (value: number) => value.toFixed(1);
const twoDecimals = (value: number) => value.toFixed(2);
const counted = (one: string, many: string) => (value: number) => {
  const whole = Math.round(value);
  return `${whole} ${whole === 1 ? one : many}`;
};

export const PASS_GOALS: Record<string, PassGoal> = {
  damage_per_min: {
    label: "Damage per minute",
    goalText: "650 or more",
    goal: 650,
    higherIsBetter: true,
    format: wholeNumber,
    valueText: (value) => `${wholeNumber(value)} damage per minute`,
  },
  deaths_per_10_min: {
    label: "Deaths per 10 minutes",
    goalText: "under 2.5",
    goal: 2.5,
    higherIsBetter: false,
    format: oneDecimal,
    valueText: (value) => `${oneDecimal(value)} deaths per 10 minutes`,
  },
  kill_participation: {
    label: "Kill participation",
    goalText: "50% or more",
    goal: 0.5,
    higherIsBetter: true,
    format: percentText,
    valueText: (value) => `${percentText(value)} kill participation`,
  },
  vision_score_per_min: {
    label: "Vision score per minute",
    goalText: "1.2 or more",
    goal: 1.2,
    higherIsBetter: true,
    format: twoDecimals,
    valueText: (value) => `${twoDecimals(value)} vision score per minute`,
  },
  gold_diff_at_15: {
    label: "Gold difference at 15 minutes",
    goalText: "0 or more",
    goal: 0,
    higherIsBetter: true,
    format: signedNumber,
    valueText: (value) => `${signedNumber(value)} gold at 15 minutes`,
  },
  early_death: {
    label: "Deaths before 10 minutes",
    goalText: "none",
    goal: 0,
    higherIsBetter: false,
    format: wholeNumber,
    valueText: (value) =>
      `${counted("death", "deaths")(value)} before 10 minutes`,
  },
  cs_at_10: {
    label: "CS at 10 minutes",
    goalText: "50 or more",
    goal: 50,
    higherIsBetter: true,
    format: wholeNumber,
    valueText: (value) => `${wholeNumber(value)} CS at 10 minutes`,
  },
  xp_at_10: {
    label: "XP at 10 minutes",
    goalText: "2,400 or more",
    goal: 2400,
    higherIsBetter: true,
    format: wholeNumber,
    valueText: (value) => `${wholeNumber(value)} XP at 10 minutes`,
  },
  gold_per_min: {
    label: "Gold per minute",
    goalText: "300 or more",
    goal: 300,
    higherIsBetter: true,
    format: wholeNumber,
    valueText: (value) => `${wholeNumber(value)} gold per minute`,
  },
  dragon_participation: {
    label: "Dragons taken",
    goalText: "2 or more",
    goal: 2,
    higherIsBetter: true,
    format: wholeNumber,
    valueText: (value) => `${counted("dragon", "dragons")(value)} taken`,
  },
  herald_participation: {
    label: "Heralds taken",
    goalText: "1 or more",
    goal: 1,
    higherIsBetter: true,
    format: wholeNumber,
    valueText: (value) => `${counted("herald", "heralds")(value)} taken`,
  },
  baron_participation: {
    label: "Barons taken",
    goalText: "1 or more",
    goal: 1,
    higherIsBetter: true,
    format: wholeNumber,
    valueText: (value) => `${counted("baron", "barons")(value)} taken`,
  },
  structure_participation: {
    label: "Structures taken",
    goalText: "1 or more",
    goal: 1,
    higherIsBetter: true,
    format: wholeNumber,
    valueText: (value) => `${counted("structure", "structures")(value)} taken`,
  },
  level_at_10: {
    label: "Level at 10 minutes",
    goalText: "6 or more",
    goal: 6,
    higherIsBetter: true,
    format: wholeNumber,
    valueText: (value) => `level ${wholeNumber(value)} at 10 minutes`,
  },
  ...Object.fromEntries(
    PATTERN_ORDER.map((pattern) => [
      PATTERN_FEATURES[pattern],
      patternDeathGoal(pattern),
    ]),
  ),
  [TEAMMATE_NEAR_SHARE]: {
    label: "Minutes near a teammate after 14:00",
    goalText: "65% or more",
    goal: 0.65,
    higherIsBetter: true,
    format: percentText,
    valueText: (value) =>
      `${percentText(value)} of minutes near a teammate after 14:00`,
  },
};

export function groupForRule(ruleName: string): string | null {
  const lowered = ruleName.toLowerCase();
  for (const [group, names] of Object.entries(RULE_GROUPS)) {
    if (names.some((name) => name.toLowerCase() === lowered)) return group;
  }
  return null;
}

export function passes(goal: PassGoal, value: number): boolean {
  if (goal.higherIsBetter) return value >= goal.goal;
  if (goal.goal === 0) return value <= 0;
  return value < goal.goal;
}

export function goalForRule(ruleName: string): PassGoal | null {
  const group = groupForRule(ruleName);
  if (group === null) return null;
  return PASS_GOALS[group] ?? null;
}

export function measureFor(
  ruleName: string,
  features: Features,
): Measure | null {
  const group = groupForRule(ruleName);
  const goal = goalForRule(ruleName);
  if (group === null || goal === null) return null;
  const value = features[group];
  if (value === undefined) return null;
  return { goal, value };
}

export function rankedProblems<T extends RankableRule>(
  rules: T[],
  drillRuleName: string | null,
): T[] {
  return rules
    .filter((rule) => rule.severity >= 3)
    .toSorted((left, right) => {
      if (right.severity !== left.severity)
        return right.severity - left.severity;
      if (left.rule_name === drillRuleName) return -1;
      if (right.rule_name === drillRuleName) return 1;
      return left.rule_name.localeCompare(right.rule_name);
    });
}

export function meterPositions(
  goal: PassGoal,
  value: number,
): MeterPositions | null {
  if (goal.goal <= 0 || value < 0) return null;
  const scaleEnd = Math.max(goal.goal * 1.5, value * 1.1);
  return {
    fillPercent: Math.min(100, (value / scaleEnd) * 100),
    goalPercent: (goal.goal / scaleEnd) * 100,
  };
}
