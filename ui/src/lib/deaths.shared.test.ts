import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import {
  type Frame,
  type Kill,
  type Participant,
  PATTERN_FEATURES,
  PATTERN_ORDER,
  PATTERNS,
  deathView,
  habitShare,
} from "./deaths";
import { groupForRule } from "./goals";

type DeathCase = {
  name: string;
  participants: Participant[];
  frames: Frame[];
  kill: Kill;
  expected: { pattern: string; region: string };
};

type HabitCase = {
  name: string;
  frames: Frame[];
  me: number;
  team: number[];
  fromMinute: number;
  expected: number | null;
};

type SharedCases = {
  patterns: {
    order: string[];
    features: Record<string, string>;
    names: Record<string, string>;
    rules: Record<string, string>;
  };
  ruleGroups: Record<string, string[]>;
  deathCases: DeathCase[];
  habitCases: HabitCase[];
};

const repoRoot = path.resolve(__dirname, "../../..");
const shared: SharedCases = JSON.parse(
  readFileSync(
    path.join(repoRoot, "tests/fixtures/death_patterns.json"),
    "utf8",
  ),
);

describe("death diagnosis shared with the Python rule engine", () => {
  it.each(shared.deathCases.map((c) => [c.name, c] as const))(
    "%s",
    (_name, deathCase) => {
      const { diagnosis } = deathView(
        deathCase.kill,
        deathCase.frames,
        deathCase.participants,
        deathCase.kill.victimId,
      );

      expect({ pattern: diagnosis.pattern, region: diagnosis.region }).toEqual(
        deathCase.expected,
      );
    },
  );

  it.each(shared.habitCases.map((c) => [c.name, c] as const))(
    "%s",
    (_name, habitCase) => {
      const share = habitShare(
        habitCase.frames,
        habitCase.me,
        habitCase.team,
        habitCase.fromMinute,
      );

      if (habitCase.expected === null) expect(share).toBeNull();
      else expect(share).toBeCloseTo(habitCase.expected, 9);
    },
  );

  it("uses the same pattern order, names, rules and feature names", () => {
    expect(PATTERN_ORDER).toEqual(shared.patterns.order);
    expect(PATTERN_FEATURES).toEqual(shared.patterns.features);
    for (const pattern of PATTERN_ORDER) {
      expect(PATTERNS[pattern].name).toBe(shared.patterns.names[pattern]);
      expect(PATTERNS[pattern].rule).toBe(shared.patterns.rules[pattern]);
    }
  });

  it("finds the feature behind every death pattern rule", () => {
    for (const [feature, ruleNames] of Object.entries(shared.ruleGroups)) {
      for (const ruleName of ruleNames) {
        expect(groupForRule(ruleName), ruleName).toBe(feature);
      }
    }
  });
});
