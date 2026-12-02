import { describe, expect, it } from "vitest";
import { phaseSummaries, worstPhase } from "./phases";

const minute = 60;

const longGame = [
  { game_time: 5, cs: 0, deaths: 0 },
  { game_time: 6 * minute, cs: 40, deaths: 1 },
  { game_time: 14 * minute, cs: 100, deaths: 1 },
  { game_time: 20 * minute, cs: 150, deaths: 3 },
  { game_time: 25 * minute, cs: 180, deaths: 4 },
  { game_time: 30 * minute, cs: 210, deaths: 7 },
];

describe("phaseSummaries", () => {
  it("counts deaths and CS gained in laning, mid game and late game", () => {
    const phases = phaseSummaries(longGame);
    expect(phases.map((phase) => phase.name)).toEqual([
      "Laning",
      "Mid game",
      "Late game",
    ]);
    expect(phases.map((phase) => phase.deaths)).toEqual([1, 2, 4]);
    expect(phases.map((phase) => phase.csGained)).toEqual([100, 80, 30]);
    expect(phases[0].csPerMinute).toBeCloseTo(100 / 14, 3);
    expect(phases[2].csPerMinute).toBeCloseTo(30 / 5, 3);
  });

  it("leaves out phases the game never reached", () => {
    const shortGame = longGame.slice(0, 4);
    expect(phaseSummaries(shortGame).map((phase) => phase.name)).toEqual([
      "Laning",
      "Mid game",
    ]);
  });

  it("has no phases without capture marks", () => {
    expect(phaseSummaries([])).toEqual([]);
  });
});

describe("worstPhase", () => {
  it("picks the phase with the most deaths", () => {
    expect(worstPhase(phaseSummaries(longGame))?.name).toBe("Late game");
  });

  it("picks none when no one died", () => {
    const clean = longGame.map((mark) => ({ ...mark, deaths: 0 }));
    expect(worstPhase(phaseSummaries(clean))).toBeNull();
  });
});
