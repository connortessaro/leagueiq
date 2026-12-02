import { describe, expect, it } from "vitest";
import { pickVerdict } from "./verdict";

describe("pickVerdict", () => {
  it("names the death pattern that happened most across the games", () => {
    const verdict = pickVerdict([
      { matchId: "NA1_3", patterns: ["outnumbered", "alone", "outnumbered"] },
      { matchId: "NA1_2", patterns: ["even"] },
      { matchId: "NA1_1", patterns: ["outnumbered", "lane"] },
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
      pickVerdict([{ matchId: "NA1_1", patterns: ["even", "alone"] }])?.pattern,
    ).toBe("alone");
  });

  it("has no verdict when there are no deaths", () => {
    expect(pickVerdict([{ matchId: "NA1_1", patterns: [] }])).toBeNull();
    expect(pickVerdict([])).toBeNull();
  });
});
