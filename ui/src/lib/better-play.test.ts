import { describe, expect, it } from "vitest";
import {
  type GameRecord,
  type PlayerStats,
  type StatFrame,
  type Step,
  betterPlay,
  mapSide,
} from "./better-play";
import {
  type Frame,
  type Kill,
  type Participant,
  type Point,
  deathView,
} from "./deaths";
import { TOWERS, WARD_SPOTS } from "./map-spots";

const KINDRED = 2;
const CAITLYN = 4;
const KARMA = 5;
const JHIN = 9;
const ZYRA = 10;
const CONTROL_WARD = 2055;

const participants: Participant[] = [
  {
    participantId: 1,
    teamId: 100,
    championName: "Gragas",
    teamPosition: "TOP",
  },
  {
    participantId: KINDRED,
    teamId: 100,
    championName: "Kindred",
    teamPosition: "JUNGLE",
  },
  {
    participantId: 3,
    teamId: 100,
    championName: "Diana",
    teamPosition: "MIDDLE",
  },
  {
    participantId: CAITLYN,
    teamId: 100,
    championName: "Caitlyn",
    teamPosition: "BOTTOM",
  },
  {
    participantId: KARMA,
    teamId: 100,
    championName: "Karma",
    teamPosition: "UTILITY",
  },
  { participantId: 6, teamId: 200, championName: "Galio", teamPosition: "TOP" },
  {
    participantId: 7,
    teamId: 200,
    championName: "Volibear",
    teamPosition: "JUNGLE",
  },
  {
    participantId: 8,
    teamId: 200,
    championName: "Vex",
    teamPosition: "MIDDLE",
  },
  {
    participantId: JHIN,
    teamId: 200,
    championName: "Jhin",
    teamPosition: "BOTTOM",
  },
  {
    participantId: ZYRA,
    teamId: 200,
    championName: "Zyra",
    teamPosition: "UTILITY",
  },
];

const TOP_SIDE: Point = { x: 2000, y: 12000 };

function stats(overrides: Partial<PlayerStats> = {}): PlayerStats {
  return {
    currentGold: 300,
    level: 3,
    health: 700,
    healthMax: 800,
    moveSpeed: 325,
    ...overrides,
  };
}

type Minute = { frame: Frame; stats: StatFrame };

function minute(
  spots: Record<number, Point>,
  statsFor: Record<number, Partial<PlayerStats>> = {},
): Minute {
  const frame: Frame = {};
  const statFrame: StatFrame = {};
  for (const p of participants) {
    frame[p.participantId] = spots[p.participantId] ?? TOP_SIDE;
    statFrame[p.participantId] = stats(statsFor[p.participantId]);
  }
  return { frame, stats: statFrame };
}

const death1Minutes: Minute[] = [
  minute({ [KINDRED]: { x: 662, y: 285 }, [JHIN]: { x: 14589, y: 14454 } }),
  minute({ [KINDRED]: { x: 3449, y: 7992 }, [JHIN]: { x: 13083, y: 3037 } }),
  minute({ [KINDRED]: { x: 3730, y: 6330 }, [JHIN]: { x: 12629, y: 2952 } }),
  minute(
    {
      [KINDRED]: { x: 9747, y: 5580 },
      [CAITLYN]: { x: 11816, y: 1123 },
      [KARMA]: { x: 11100, y: 1648 },
      [JHIN]: { x: 12491, y: 2108 },
      [ZYRA]: { x: 12509, y: 1624 },
    },
    {
      [KINDRED]: { level: 3, moveSpeed: 325 },
      [CAITLYN]: { level: 3 },
      [KARMA]: { level: 3 },
      [JHIN]: { currentGold: 617, level: 3, health: 384, healthMax: 1027 },
    },
  ),
];

const death1: Kill = {
  timestamp: 199_910,
  killerId: KINDRED,
  victimId: JHIN,
  assistingIds: [CAITLYN, KARMA],
  position: { x: 13942, y: 4096 },
};

function game(minutes: Minute[], extra: Partial<GameRecord> = {}): GameRecord {
  return {
    participants,
    frames: minutes.map((m) => m.frame),
    stats: minutes.map((m) => m.stats),
    wards: [],
    purchases: [],
    towersDown: [],
    me: JHIN,
    ...extra,
  };
}

function playFor(death: Kill, record: GameRecord) {
  const view = deathView(death, record.frames, record.participants, record.me);
  return betterPlay(death, view, record);
}

function stepOf<K extends Step["kind"]>(steps: Step[], kind: K) {
  return steps.find(
    (step): step is Extract<Step, { kind: K }> => step.kind === kind,
  );
}

function withJhin(
  minutes: Minute[],
  at: number,
  change: Partial<PlayerStats>,
): Minute[] {
  return minutes.map((m, index) =>
    index === at
      ? {
          frame: m.frame,
          stats: { ...m.stats, [JHIN]: { ...m.stats[JHIN], ...change } },
        }
      : m,
  );
}

function withSpot(
  minutes: Minute[],
  at: number,
  id: number,
  point: Point,
): Minute[] {
  return minutes.map((m, index) =>
    index === at ? { frame: { ...m.frame, [id]: point }, stats: m.stats } : m,
  );
}

describe("betterPlay on death 1 of NA1_5689987756", () => {
  const play = playFor(death1, game(death1Minutes));

  it("says to back first, then reads Kindred, then wards the bot river mouth", () => {
    expect(play.steps.map((step) => step.kind)).toEqual([
      "back",
      "jungler",
      "ward",
    ]);
  });

  it("backs on your health and gold at 3:00", () => {
    const back = stepOf(play.steps, "back");
    expect(back?.minute).toBe(3);
    expect(back?.healthShare).toBeCloseTo(384 / 1027, 5);
    expect(back?.gold).toBe(617);
  });

  it("shows Kindred was top side at 2:00 and 14 seconds away at 3:00", () => {
    const jungler = stepOf(play.steps, "jungler");
    expect(jungler?.championName).toBe("Kindred");
    expect(jungler?.seenOtherSide).toEqual({ minute: 2, side: "top" });
    expect(jungler?.nowSide).toBe("bot");
    expect(jungler?.secondsAway).toBe(14);
  });

  it("picks the ward spot on Kindred's way in that you could reach", () => {
    expect(play.ward?.spot).toEqual(
      WARD_SPOTS.find((spot) => spot.name === "the bot river mouth"),
    );
    expect(play.ward?.warningSeconds).toBe(7);
  });

  it("tracks Kindred once even though she is both killer and jungler", () => {
    const names = play.tracks.map((track) => track.championName);
    expect(names.toSorted()).toEqual(["Caitlyn", "Karma", "Kindred"]);
    expect(
      play.tracks.find((t) => t.championName === "Kindred")?.points,
    ).toHaveLength(4);
  });

  it("reports your gold, health and level, and the killers' levels", () => {
    expect(play.you).toEqual({ gold: 617, healthShare: 384 / 1027, level: 3 });
    expect(play.killers.map((k) => [k.championName, k.level])).toEqual([
      ["Kindred", 3],
      ["Caitlyn", 3],
      ["Karma", 3],
    ]);
  });
});

describe("mapSide", () => {
  it("splits the map at mid lane, and calls mid lane neither side", () => {
    expect(mapSide({ x: 3730, y: 6330 })).toBe("top");
    expect(mapSide({ x: 9747, y: 5580 })).toBe("bot");
    expect(mapSide({ x: 7400, y: 7500 })).toBe("mid");
  });
});

describe("betterPlay rules", () => {
  it("does not say back at exactly half health", () => {
    const minutes = withJhin(death1Minutes, 3, {
      health: 500,
      healthMax: 1000,
    });
    expect(
      stepOf(playFor(death1, game(minutes)).steps, "back"),
    ).toBeUndefined();
  });

  it("says back just under half health", () => {
    const minutes = withJhin(death1Minutes, 3, {
      health: 499,
      healthMax: 1000,
    });
    expect(stepOf(playFor(death1, game(minutes)).steps, "back")).toBeDefined();
  });

  it("skips the jungler read when the jungler is more than 20 seconds away", () => {
    const minutes = withSpot(death1Minutes, 3, KINDRED, { x: 3000, y: 11000 });
    expect(
      stepOf(playFor(death1, game(minutes)).steps, "jungler"),
    ).toBeUndefined();
  });

  it("names no earlier side when the jungler stayed on one side", () => {
    let minutes = withSpot(death1Minutes, 1, KINDRED, { x: 9000, y: 3000 });
    minutes = withSpot(minutes, 2, KINDRED, { x: 9500, y: 4000 });
    const jungler = stepOf(playFor(death1, game(minutes)).steps, "jungler");
    expect(jungler?.seenOtherSide).toBeNull();
  });

  it("suggests no ward when no spot is near the killer's way in", () => {
    const minutes = withSpot(death1Minutes, 3, KINDRED, { x: 14000, y: 7000 });
    expect(playFor(death1, game(minutes)).ward).toBeNull();
  });

  it("suggests no ward you could not walk to", () => {
    const minutes = withSpot(death1Minutes, 3, JHIN, { x: 14200, y: 9000 });
    expect(playFor(death1, game(minutes)).ward).toBeNull();
  });

  it("skips the jungler read when the jungler was not in the kill", () => {
    const withoutJungler: Kill = { ...death1, killerId: CAITLYN, assistingIds: [KARMA] };
    const play = playFor(withoutJungler, game(death1Minutes));

    expect(stepOf(play.steps, "jungler")).toBeUndefined();
    expect(play.tracks.map((t) => t.championName).toSorted()).toEqual(["Caitlyn", "Karma"]);
  });

  it("suggests no ward against your lane opponent", () => {
    const laneDeath: Kill = { ...death1, killerId: CAITLYN, assistingIds: [] };
    const play = playFor(laneDeath, game(death1Minutes));

    expect(play.ward).toBeNull();
    expect(stepOf(play.steps, "ward")).toBeUndefined();
  });

  it("calls out a level lead in a lane death", () => {
    const laneDeath: Kill = { ...death1, killerId: CAITLYN, assistingIds: [] };
    const minutes = death1Minutes.map((m, index) =>
      index === 3
        ? {
            frame: m.frame,
            stats: { ...m.stats, [CAITLYN]: { ...m.stats[CAITLYN], level: 4 } },
          }
        : m,
    );
    const level = stepOf(playFor(laneDeath, game(minutes)).steps, "level");
    expect(level).toEqual({
      kind: "level",
      championName: "Caitlyn",
      theirLevel: 4,
      yourLevel: 3,
    });
  });

  it("says nothing about levels when they are even", () => {
    const laneDeath: Kill = { ...death1, killerId: CAITLYN, assistingIds: [] };
    expect(
      stepOf(playFor(laneDeath, game(death1Minutes)).steps, "level"),
    ).toBeUndefined();
  });

  it("sends you to your nearest standing tower behind you when healthy and the jungler is close", () => {
    const minutes = withJhin(death1Minutes, 3, {
      health: 900,
      healthMax: 1000,
    });
    const retreat = stepOf(playFor(death1, game(minutes)).steps, "retreat");
    expect(retreat?.tower).toEqual(
      TOWERS.find(
        (t) =>
          t.teamId === 200 &&
          t.lane === "BOT_LANE" &&
          t.towerType === "OUTER_TURRET",
      ),
    );
  });

  it("skips a tower that already fell", () => {
    const minutes = withJhin(death1Minutes, 3, {
      health: 900,
      healthMax: 1000,
    });
    const record = game(minutes, {
      towersDown: [
        {
          timestamp: 100_000,
          teamId: 200,
          lane: "BOT_LANE",
          towerType: "OUTER_TURRET",
          point: { x: 13861, y: 4516 },
        },
      ],
    });
    const retreat = stepOf(playFor(death1, record).steps, "retreat");
    expect(retreat?.tower.towerType).toBe("INNER_TURRET");
  });

  it("falls back to the pattern's rule when nothing else applies", () => {
    let minutes = withJhin(death1Minutes, 3, { health: 900, healthMax: 1000 });
    minutes = withSpot(minutes, 3, KINDRED, { x: 14000, y: 7000 });
    minutes = withSpot(minutes, 1, KINDRED, { x: 14000, y: 7000 });
    minutes = withSpot(minutes, 2, KINDRED, { x: 14000, y: 7000 });
    const far = minutes.map((m) => ({
      frame: m.frame,
      stats: { ...m.stats, [KINDRED]: { ...m.stats[KINDRED], moveSpeed: 100 } },
    }));
    const play = playFor(death1, game(far));
    expect(play.steps).toEqual([{ kind: "rule", pattern: "outnumbered" }]);
  });

  it("gives at most 3 steps", () => {
    const record = game(
      withJhin(death1Minutes, 3, { health: 100, healthMax: 1000 }),
    );
    expect(playFor(death1, record).steps.length).toBeLessThanOrEqual(3);
  });

  it("counts control wards bought before the death and wards placed in the minute before", () => {
    const record = game(death1Minutes, {
      purchases: [
        { timestamp: 20_000, participantId: JHIN, itemId: CONTROL_WARD },
        { timestamp: 30_000, participantId: JHIN, itemId: 1036 },
        { timestamp: 50_000, participantId: ZYRA, itemId: CONTROL_WARD },
        { timestamp: 250_000, participantId: JHIN, itemId: CONTROL_WARD },
      ],
      wards: [
        { timestamp: 94_614, participantId: JHIN, wardType: "YELLOW_TRINKET" },
        { timestamp: 170_175, participantId: JHIN, wardType: "UNDEFINED" },
        { timestamp: 180_000, participantId: ZYRA, wardType: "YELLOW_TRINKET" },
      ],
    });
    const play = playFor(death1, record);
    expect(play.controlWardsBought).toBe(1);
    expect(play.wardsInLastMinute).toBe(1);
  });
});
