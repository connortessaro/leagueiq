import { describe, expect, it } from "vitest";
import {
  PASS_GOALS,
  goalForRule,
  groupForRule,
  measureFor,
  meterPositions,
  passes,
  rankedProblems,
} from "./goals";

const lastGameFeatures = {
  damage_per_min: 432.37,
  deaths_per_10_min: 2.9,
  kill_participation: 0.29,
  vision_score_per_min: 0.55,
  gold_diff_at_15: -599,
  early_death: 1,
  dragon_participation: 2,
};

describe("groupForRule", () => {
  it("finds the feature a rule was scored from, ignoring case", () => {
    expect(groupForRule("Below Average Damage Output")).toBe("damage_per_min");
    expect(groupForRule("many deaths")).toBe("deaths_per_10_min");
    expect(groupForRule("Early Deaths")).toBe("early_death");
    expect(groupForRule("Something New")).toBeNull();
  });
});

describe("passes", () => {
  it("passes at the same edge where the engine stops firing a rule at severity 3 or more", () => {
    const edges: [string, number, number][] = [
      ["damage_per_min", 650, 649.9],
      ["kill_participation", 0.5, 0.49],
      ["vision_score_per_min", 1.2, 1.19],
      ["gold_diff_at_15", 0, -1],
      ["cs_at_10", 50, 49],
      ["xp_at_10", 2400, 2399],
      ["gold_per_min", 300, 299],
      ["dragon_participation", 2, 1],
      ["level_at_10", 6, 5],
      ["herald_participation", 1, 0],
      ["baron_participation", 1, 0],
      ["structure_participation", 1, 0],
      ["lane_deaths", 1, 2],
      ["caught_alone_deaths", 1, 2],
      ["outnumbered_deaths", 1, 2],
      ["teamfight_deaths", 1, 2],
      ["even_fight_deaths", 1, 2],
      ["teammate_near_share", 0.65, 0.64],
    ];
    for (const [group, passing, failing] of edges) {
      expect(passes(PASS_GOALS[group], passing), group).toBe(true);
      expect(passes(PASS_GOALS[group], failing), group).toBe(false);
    }
  });

  it("passes deaths only under the limit, and early deaths only at zero", () => {
    expect(passes(PASS_GOALS.deaths_per_10_min, 2.49)).toBe(true);
    expect(passes(PASS_GOALS.deaths_per_10_min, 2.5)).toBe(false);
    expect(passes(PASS_GOALS.early_death, 0)).toBe(true);
    expect(passes(PASS_GOALS.early_death, 1)).toBe(false);
  });
});

describe("measureFor and goalForRule", () => {
  it("pairs a rule with its goal and the game's value", () => {
    const measure = measureFor("Below Average Damage Output", lastGameFeatures);
    expect(measure?.goal).toBe(PASS_GOALS.damage_per_min);
    expect(measure?.value).toBe(432.37);
  });

  it("has no measure when the game did not record the feature", () => {
    expect(measureFor("Poor Early CS", lastGameFeatures)).toBeNull();
    expect(goalForRule("Poor Early CS")).toBe(PASS_GOALS.cs_at_10);
  });

  it("measures a death pattern drill by last game's count of that pattern", () => {
    const measure = measureFor("Outnumbered: 2+ deaths", {
      outnumbered_deaths: 3,
      caught_alone_deaths: 1,
    });
    expect(measure?.goal).toBe(PASS_GOALS.outnumbered_deaths);
    expect(measure?.value).toBe(3);
    expect(meterPositions(PASS_GOALS.outnumbered_deaths, 3)).not.toBeNull();
  });

  it("has no goal for a rule outside every group", () => {
    expect(measureFor("Something New", lastGameFeatures)).toBeNull();
    expect(goalForRule("Something New")).toBeNull();
  });
});

describe("rankedProblems", () => {
  const rules = [
    { rule_name: "Decent Early CS", severity: 2 },
    { rule_name: "Many Deaths", severity: 4 },
    { rule_name: "Slight Gold Deficit", severity: 3 },
    { rule_name: "Poor Vision Control", severity: 4 },
    { rule_name: "Below Average Damage Output", severity: 4 },
  ];

  it("keeps severity 3 and up, worst first, then by name", () => {
    expect(rankedProblems(rules, null).map((rule) => rule.rule_name)).toEqual([
      "Below Average Damage Output",
      "Many Deaths",
      "Poor Vision Control",
      "Slight Gold Deficit",
    ]);
  });

  it("puts the drill's rule first among rules of the same severity", () => {
    expect(
      rankedProblems(rules, "Poor Vision Control").map(
        (rule) => rule.rule_name,
      ),
    ).toEqual([
      "Poor Vision Control",
      "Below Average Damage Output",
      "Many Deaths",
      "Slight Gold Deficit",
    ]);
  });

  it("does not reorder the rules it was given", () => {
    rankedProblems(rules, null);
    expect(rules[0].rule_name).toBe("Decent Early CS");
  });
});

describe("meterPositions", () => {
  it("puts the goal two thirds along when the value is below the goal", () => {
    const positions = meterPositions(PASS_GOALS.damage_per_min, 432.37);
    expect(positions?.goalPercent).toBeCloseTo(66.67, 1);
    expect(positions?.fillPercent).toBeCloseTo(44.34, 1);
  });

  it("stretches the scale past a value far above the goal", () => {
    const positions = meterPositions(PASS_GOALS.damage_per_min, 1300);
    expect(positions?.fillPercent).toBeCloseTo(90.9, 1);
    expect(positions?.goalPercent).toBeCloseTo(45.45, 1);
  });

  it("draws no meter for a goal of zero or a negative value", () => {
    expect(meterPositions(PASS_GOALS.gold_diff_at_15, 100)).toBeNull();
    expect(meterPositions(PASS_GOALS.damage_per_min, -1)).toBeNull();
  });
});
