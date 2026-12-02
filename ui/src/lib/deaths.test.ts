import { describe, expect, it } from "vitest";
import {
  type Frame,
  type Kill,
  type Participant,
  type Point,
  deathView,
  diagnoseDeath,
  positionsAt,
  habitShare,
  mapPercent,
  mapRegion,
  patternCounts,
  pickContrast,
} from "./deaths";

const ME = 9;
const ALLIES = [6, 7, 8, 10];
const ENEMIES = [1, 2, 3, 4, 5];
const FAR_AWAY: Point = { x: 14500, y: 14500 };
const BOT_LANE: Point = { x: 13516, y: 4605 };
const BOT_SIDE_JUNGLE: Point = { x: 9800, y: 3500 };

const participants: Participant[] = [
  ...ENEMIES.map((participantId) => ({
    participantId,
    teamId: 100,
    championName: `Enemy${participantId}`,
    teamPosition: "",
  })),
  ...[...ALLIES, ME].map((participantId) => ({
    participantId,
    teamId: 200,
    championName: participantId === ME ? "Jhin" : `Ally${participantId}`,
    teamPosition: "",
  })),
];

function frameWith(spots: Record<number, Point>): Frame {
  const frame: Frame = {};
  for (const id of [...ENEMIES, ...ALLIES, ME]) frame[id] = FAR_AWAY;
  return { ...frame, ...spots };
}

function death(
  minutes: number,
  position: Point,
  killerId: number,
  assistingIds: number[] = [],
): Kill {
  return {
    timestamp: minutes * 60_000,
    killerId,
    victimId: ME,
    assistingIds,
    position,
  };
}

function westOf(point: Point, units: number): Point {
  return { x: point.x - units, y: point.y };
}

describe("diagnoseDeath", () => {
  it("calls a death caught alone when no ally is within 2000 units", () => {
    const kill = death(22.05, BOT_LANE, 3);
    const frame = frameWith({ 6: westOf(BOT_LANE, 3000) });

    const diagnosis = diagnoseDeath(kill, frame, participants);

    expect(diagnosis.pattern).toBe("alone");
    expect(diagnosis.enemiesInvolved).toEqual([3]);
    expect(diagnosis.nearestAlly).toEqual({ participantId: 6, distance: 3000 });
  });

  it("counts an ally exactly 2000 units away as nearby", () => {
    const kill = death(22, BOT_LANE, 3);

    expect(
      diagnoseDeath(
        kill,
        frameWith({ 6: westOf(BOT_LANE, 2000) }),
        participants,
      ).alliesNearby,
    ).toEqual([6]);
    expect(
      diagnoseDeath(
        kill,
        frameWith({ 6: westOf(BOT_LANE, 2001) }),
        participants,
      ).alliesNearby,
    ).toEqual([]);
  });

  it("counts enemies within 2000 units", () => {
    const kill = death(22, BOT_LANE, 3);
    const frame = frameWith({
      3: westOf(BOT_LANE, 500),
      4: westOf(BOT_LANE, 2500),
    });

    expect(diagnoseDeath(kill, frame, participants).enemiesNearby).toEqual([3]);
  });

  it("calls a lane death before 14:00 in a lane with at most 2 enemies", () => {
    const kill = death(13.99, BOT_LANE, 1, [5]);

    expect(diagnoseDeath(kill, frameWith({}), participants).pattern).toBe(
      "lane",
    );
  });

  it("stops calling lane deaths at 14:00", () => {
    const kill = death(14, BOT_LANE, 1);

    expect(diagnoseDeath(kill, frameWith({}), participants).pattern).toBe(
      "alone",
    );
  });

  it("does not call a jungle death before 14:00 a lane death", () => {
    const kill = death(8, BOT_SIDE_JUNGLE, 2);

    expect(diagnoseDeath(kill, frameWith({}), participants).pattern).toBe(
      "alone",
    );
  });

  it("calls 2 or more enemies on you with no teammate near outnumbered, not caught alone", () => {
    const frame = frameWith({ 6: westOf(BOT_LANE, 3000) });

    expect(
      diagnoseDeath(death(22, BOT_LANE, 1, [2]), frame, participants).pattern,
    ).toBe("outnumbered");
    expect(
      diagnoseDeath(death(22, BOT_LANE, 1), frame, participants).pattern,
    ).toBe("alone");
  });

  it("calls a lane gank by 3 enemies with one ally near outnumbered", () => {
    const kill = death(8, BOT_LANE, 1, [2, 5]);
    const frame = frameWith({ 10: westOf(BOT_LANE, 400) });

    expect(diagnoseDeath(kill, frame, participants).pattern).toBe(
      "outnumbered",
    );
  });

  it("calls outnumbered when enemies are more than allies near plus one", () => {
    const frame = frameWith({ 10: westOf(BOT_LANE, 400) });

    expect(
      diagnoseDeath(death(20, BOT_LANE, 1, [2, 5]), frame, participants)
        .pattern,
    ).toBe("outnumbered");
    expect(
      diagnoseDeath(death(20, BOT_LANE, 1, [2]), frame, participants).pattern,
    ).toBe("even");
  });

  it("calls a teamfight with 2 allies near and 3 enemies involved", () => {
    const frame = frameWith({
      10: westOf(BOT_LANE, 400),
      8: westOf(BOT_LANE, 900),
    });

    expect(
      diagnoseDeath(death(25, BOT_LANE, 1, [2, 5]), frame, participants)
        .pattern,
    ).toBe("teamfight");
    expect(
      diagnoseDeath(death(25, BOT_LANE, 1, [2, 4, 5]), frame, participants)
        .pattern,
    ).toBe("outnumbered");
  });

  it("does not count a minion or tower kill as an enemy involved", () => {
    const kill = death(20, BOT_LANE, 0);

    const diagnosis = diagnoseDeath(kill, frameWith({}), participants);

    expect(diagnosis.enemiesInvolved).toEqual([]);
    expect(diagnosis.pattern).toBe("even");
  });

  it("names the map region of the death", () => {
    expect(
      diagnoseDeath(death(20, BOT_LANE, 3), frameWith({}), participants).region,
    ).toBe("bot lane");
  });
});

describe("positionsAt", () => {
  it("moves each player along a straight line between the two minute marks", () => {
    const frames: Frame[] = [
      { 1: { x: 0, y: 0 } },
      { 1: { x: 600, y: 1200 } },
    ];

    expect(positionsAt(frames, 15_000)[1]).toEqual({ x: 150, y: 300 });
  });

  it("keeps the last known spot after the final minute mark", () => {
    const frames: Frame[] = [{ 1: { x: 0, y: 0 } }, { 1: { x: 600, y: 0 } }];

    expect(positionsAt(frames, 90_000)[1]).toEqual({ x: 600, y: 0 });
  });
});

describe("mapRegion", () => {
  it.each([
    [{ x: 400, y: 400 }, "blue base"],
    [{ x: 14589, y: 14454 }, "red base"],
    [{ x: 7400, y: 7400 }, "mid lane"],
    [{ x: 1500, y: 9000 }, "top lane"],
    [{ x: 6000, y: 13800 }, "top lane"],
    [{ x: 13516, y: 4605 }, "bot lane"],
    [{ x: 9000, y: 1000 }, "bot lane"],
    [{ x: 4500, y: 10300 }, "river"],
    [{ x: 10200, y: 4600 }, "river"],
    [{ x: 3500, y: 7500 }, "top side jungle"],
    [{ x: 9800, y: 3500 }, "bot side jungle"],
  ] as const)("puts %o in the %s", (point, region) => {
    expect(mapRegion(point)).toBe(region);
  });
});

describe("habitShare", () => {
  function minute(myPoint: Point, allyPoint: Point): Frame {
    return { [ME]: myPoint, 6: allyPoint, 1: myPoint };
  }

  it("is the share of minutes from the start minute with a teammate within 2000 units", () => {
    const frames = [
      ...Array.from({ length: 14 }, () => minute(BOT_LANE, FAR_AWAY)),
      minute(BOT_LANE, westOf(BOT_LANE, 2000)),
      minute(BOT_LANE, FAR_AWAY),
      minute(BOT_LANE, westOf(BOT_LANE, 100)),
    ];

    expect(habitShare(frames, ME, [6], 14)).toBeCloseTo(2 / 3, 5);
  });

  it("ignores enemies standing next to you", () => {
    const frames = Array.from({ length: 16 }, () => minute(BOT_LANE, FAR_AWAY));

    expect(habitShare(frames, ME, [6], 14)).toBe(0);
  });

  it("is null when the game ended before the start minute", () => {
    const frames = Array.from({ length: 14 }, () => minute(BOT_LANE, BOT_LANE));

    expect(habitShare(frames, ME, [6], 14)).toBeNull();
  });
});

describe("mapPercent", () => {
  it("puts the bottom left of the minimap at 0% left, 100% top", () => {
    expect(mapPercent({ x: -120, y: -120 })).toEqual({ left: 0, top: 100 });
  });

  it("puts the top right of the minimap at 100% left, 0% top", () => {
    expect(mapPercent({ x: 14870, y: 14980 })).toEqual({ left: 100, top: 0 });
  });
});

describe("deathView", () => {
  const frames: Frame[] = Array.from({ length: 30 }, (_, minuteIndex) =>
    frameWith({
      [ME]: { x: minuteIndex * 100, y: 0 },
      3: { x: 5000 + minuteIndex, y: 0 },
    }),
  );

  it("shows the minute before the death and your path over the 3 minutes before it", () => {
    const view = deathView(death(22.05, BOT_LANE, 3), frames, participants, ME);

    expect(view.beforeMinute).toBe(22);
    expect(view.path).toEqual([
      { x: 1900, y: 0 },
      { x: 2000, y: 0 },
      { x: 2100, y: 0 },
      { x: 2200, y: 0 },
    ]);
    expect(view.players.find((p) => p.participantId === ME)?.side).toBe("me");
    expect(view.players).toHaveLength(10);
  });

  it("draws attackers from where they stood at the moment of the death", () => {
    const view = deathView(
      death(22.6, BOT_LANE, 3, [4]),
      frames,
      participants,
      ME,
    );

    const from = Object.fromEntries(view.attackers.map((a) => [a.participantId, a.from]));
    expect(from[3].x).toBeCloseTo(5022.6, 5);
    expect(from[4]).toEqual(FAR_AWAY);
  });

  it("shows everyone where they were when you died, with you at the kill spot", () => {
    const view = deathView(death(22.5, BOT_LANE, 3), frames, participants, ME);
    const at = Object.fromEntries(view.playersAtDeath.map((p) => [p.participantId, p.point]));

    expect(at[ME]).toEqual(BOT_LANE);
    expect(at[3].x).toBeCloseTo(5022.5, 5);
    expect(view.playersAtDeath).toHaveLength(10);
  });

  it("says how many seconds before the death the guess map is", () => {
    expect(deathView(death(3 + 19 / 60, BOT_LANE, 3), frames, participants, ME).secondsBefore).toBe(19);
  });

  it("measures the nearest teammate where they were when you died", () => {
    const moving: Frame[] = Array.from({ length: 30 }, (_, minuteIndex) =>
      frameWith({ 6: westOf(BOT_LANE, minuteIndex === 22 ? 4000 : 0) }),
    );
    const view = deathView(death(22.75, BOT_LANE, 3), moving, participants, ME);

    expect(view.nearestAlly?.distance).toBeCloseTo(1000, 5);
    expect(view.diagnosis.pattern).toBe("even");
  });

  it("leaves the 0:00 fountain spot out of the path for an early death", () => {
    const view = deathView(death(3.3, BOT_LANE, 3), frames, participants, ME);

    expect(view.path).toEqual([
      { x: 100, y: 0 },
      { x: 200, y: 0 },
      { x: 300, y: 0 },
    ]);
  });
});

describe("patternCounts", () => {
  it("counts deaths per pattern, most common first", () => {
    expect(
      patternCounts(["alone", "lane", "alone", "teamfight", "alone", "lane"]),
    ).toEqual([
      { pattern: "alone", count: 3 },
      { pattern: "lane", count: 2 },
      { pattern: "teamfight", count: 1 },
    ]);
  });
});

describe("pickContrast", () => {
  const long = (id: string, share: number) => ({ id, durationSeconds: 1800, share });

  it("picks the long game where the habit was best", () => {
    expect(pickContrast(0.4, [long("a", 0.5), long("b", 0.78)])?.id).toBe("b");
  });

  it("ignores games too short to say anything after 14:00", () => {
    expect(pickContrast(0.4, [{ id: "short", durationSeconds: 1008, share: 0.9 }])).toBeNull();
  });

  it("shows nothing when no game beat this one", () => {
    expect(pickContrast(0.6, [long("a", 0.5)])).toBeNull();
  });

  it("shows nothing without this game's share", () => {
    expect(pickContrast(null, [long("a", 0.9)])).toBeNull();
  });
});
