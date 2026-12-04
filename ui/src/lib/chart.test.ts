import { describe, expect, it } from "vitest";
import {
  deathMoments,
  nearestIndex,
  niceTicks,
  gameClock,
  scaleLinear,
  timelineFacts,
} from "./chart";

describe("deathMoments", () => {
  it("returns each mark where the death count went up, with how many deaths", () => {
    const marks = [
      { game_time: 30, deaths: 0 },
      { game_time: 60, deaths: 1 },
      { game_time: 90, deaths: 1 },
      { game_time: 120, deaths: 3 },
    ];
    expect(deathMoments(marks)).toEqual([
      { mark: { game_time: 60, deaths: 1 }, count: 1 },
      { mark: { game_time: 120, deaths: 3 }, count: 2 },
    ]);
  });

  it("counts a death already on the first mark", () => {
    expect(deathMoments([{ game_time: 200, deaths: 1 }])).toEqual([
      { mark: { game_time: 200, deaths: 1 }, count: 1 },
    ]);
  });

  it("adds up to the final death count", () => {
    const marks = [0, 1, 1, 3, 3, 4].map((deaths, i) => ({ game_time: i * 30, deaths }));
    const total = deathMoments(marks).reduce((sum, moment) => sum + moment.count, 0);
    expect(total).toBe(4);
  });
});

describe("timelineFacts and gameClock", () => {
  const marks = [
    { game_time: 30, cs: 0, level: 1, kills: 0, deaths: 0, assists: 0 },
    { game_time: 600, cs: 60, level: 6, kills: 0, deaths: 1, assists: 1 },
    { game_time: 1200, cs: 140, level: 11, kills: 2, deaths: 3, assists: 2 },
  ];

  it("collects the length, final CS and the minute of each death", () => {
    expect(timelineFacts(marks)).toEqual({
      minutes: 20,
      finalCs: 140,
      deaths: 3,
      deathMinutes: [10, 20],
    });
  });

  it("has no death minutes for a game without deaths", () => {
    expect(timelineFacts([marks[0]])?.deathMinutes).toEqual([]);
  });

  it("has no facts without marks", () => {
    expect(timelineFacts([])).toBeNull();
  });

  it("formats game seconds as a clock", () => {
    expect(gameClock(600)).toBe("10:00");
    expect(gameClock(2252.17)).toBe("37:32");
  });
});

describe("niceTicks", () => {
  it("rounds to clean steps that cover the maximum", () => {
    expect(niceTicks(220, 5)).toEqual([0, 50, 100, 150, 200, 250]);
    expect(niceTicks(38, 8)).toEqual([0, 5, 10, 15, 20, 25, 30, 35, 40]);
  });

  it("returns a single zero tick for an empty range", () => {
    expect(niceTicks(0, 5)).toEqual([0]);
  });
});

describe("scaleLinear", () => {
  it("maps a domain onto a range", () => {
    const x = scaleLinear([0, 40], [10, 410]);
    expect(x(0)).toBe(10);
    expect(x(20)).toBe(210);
    expect(x(40)).toBe(410);
  });

  it("puts every value in the middle when the domain is flat", () => {
    const y = scaleLinear([5, 5], [100, 0]);
    expect(y(5)).toBe(50);
  });
});

describe("nearestIndex", () => {
  it("snaps to the closest x", () => {
    expect(nearestIndex([0, 10, 20, 30], 14)).toBe(1);
    expect(nearestIndex([0, 10, 20, 30], 16)).toBe(2);
    expect(nearestIndex([0, 10, 20, 30], -5)).toBe(0);
    expect(nearestIndex([0, 10, 20, 30], 99)).toBe(3);
  });
});
