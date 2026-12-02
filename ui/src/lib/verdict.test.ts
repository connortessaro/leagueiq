import { describe, expect, it } from "vitest";
import type { PatternId } from "./deaths";
import { pickVerdict } from "./verdict";

function counts(
  some: Partial<Record<PatternId, number>>,
): Record<PatternId, number> {
  return { lane: 0, alone: 0, outnumbered: 0, teamfight: 0, even: 0, ...some };
}

describe("pickVerdict", () => {
  it("names the death pattern that happened most across the games", () => {
    const verdict = pickVerdict([
      { matchId: "NA1_3", counts: counts({ outnumbered: 2, alone: 1 }) },
      { matchId: "NA1_2", counts: counts({ even: 1 }) },
      { matchId: "NA1_1", counts: counts({ outnumbered: 1, lane: 1 }) },
    ]);

    expect(verdict).toEqual({
      pattern: "outnumbered",
      deaths: 3,
      totalDeaths: 6,
      games: 3,
      lastGameMatchId: "NA1_3",
      lastGameDeaths: 3,
      lastGameMatching: 2,
    });
  });

  it("breaks a tie in the order the death review lists patterns", () => {
    expect(
      pickVerdict([{ matchId: "NA1_1", counts: counts({ even: 1, alone: 1 }) }])
        ?.pattern,
    ).toBe("alone");
  });

  it("has no verdict when there are no deaths", () => {
    expect(pickVerdict([{ matchId: "NA1_1", counts: counts({}) }])).toBeNull();
    expect(pickVerdict([])).toBeNull();
  });
});
