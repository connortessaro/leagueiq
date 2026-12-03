import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import Database from "better-sqlite3";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

const repoRoot = path.resolve(__dirname, "../../..");
const folder = mkdtempSync(path.join(tmpdir(), "leagueiq-deaths-"));
const dbPath = path.join(folder, "test.db");
process.env.LEAGUEIQ_DB_PATH = dbPath;

const PUUID = "riot-puuid";
const ME = 2;
const ALLY = 3;
const ENEMY = 1;
const LANE = { x: 13000, y: 4000 };
const FAR = { x: 1000, y: 13000 };

function createDatabase() {
  execFileSync(
    "uv",
    [
      "run",
      "--project",
      repoRoot,
      "python",
      "-c",
      `import storage.db as db; db.open_connection(${JSON.stringify(dbPath)}); db.init_db(); db.close_connection()`,
    ],
    { cwd: repoRoot, stdio: "pipe" },
  );
  const database = new Database(dbPath);
  const account = database.prepare(
    "INSERT INTO accounts (puuid, riot_id, tag_line) VALUES (?, 'me', '1103')",
  );
  account.run(PUUID);
  account.run("local:me#1");
  const match = database.prepare(
    `INSERT INTO matches (match_id, puuid, match_date, game_duration, champion_name,
       kills, deaths, assists, win) VALUES (?, ?, ?, ?, 'Jhin', ?, ?, ?, ?)`,
  );
  match.run("NA1_NEW", PUUID, 4000, 2275, 5, 11, 4, 0);
  match.run("NA1_OLD", PUUID, 3000, 1800, 17, 4, 16, 1);
  match.run("NA1_FEW", PUUID, 2000, 1200, 8, 1, 3, 1);
  match.run("NA1_NOLINE", PUUID, 1000, 1800, 9, 0, 9, 1);
  match.run("LIVE_1", "local:me#1", 5000, 1800, 2, 3, 4, null);

  const participant = database.prepare(
    `INSERT INTO match_participants (match_id, participant_id, puuid, team_id, champion_name,
       team_position) VALUES (?, ?, ?, ?, ?, ?)`,
  );
  const position = database.prepare(
    `INSERT INTO participant_frames (match_id, minute, participant_id, x, y, current_gold,
       level, health, health_max, move_speed, jungle_cs) VALUES (?, ?, ?, ?, ?, 500, 6, 400, 1000, 345, 0)`,
  );
  function timeline(
    matchId: string,
    allyNearFromMinute14: (minute: number) => boolean,
  ) {
    participant.run(matchId, ENEMY, "riot-enemy", 100, "Diana", "MIDDLE");
    participant.run(matchId, ME, PUUID, 200, "Jhin", "BOTTOM");
    participant.run(matchId, ALLY, "riot-ally", 200, "Zyra", "UTILITY");
    for (let minute = 0; minute <= 16; minute += 1) {
      position.run(matchId, minute, ENEMY, FAR.x, FAR.y);
      position.run(matchId, minute, ME, LANE.x, LANE.y);
      const allyNear = minute < 14 || allyNearFromMinute14(minute);
      const allySpot = allyNear ? LANE : FAR;
      position.run(matchId, minute, ALLY, allySpot.x, allySpot.y);
    }
  }
  timeline("NA1_NEW", () => false);
  timeline("NA1_OLD", (minute) => minute === 14);
  timeline("NA1_FEW", () => true);

  const kill = database.prepare(
    `INSERT INTO champion_kills (match_id, timestamp, killer_id, victim_id, assisting_ids, x, y)
     VALUES (?, ?, ?, ?, ?, ?, ?)`,
  );
  kill.run("NA1_NEW", 900_000, ENEMY, ME, "[]", LANE.x, LANE.y);
  kill.run("NA1_NEW", 300_000, ENEMY, ME, "[4, 5]", LANE.x, LANE.y);
  kill.run("NA1_NEW", 400_000, ME, ENEMY, "[3]", LANE.x, LANE.y);
  database
    .prepare(
      "INSERT INTO ward_events (match_id, timestamp, participant_id, ward_type) VALUES (?, ?, ?, ?)",
    )
    .run("NA1_NEW", 250_000, ME, "YELLOW_TRINKET");
  database
    .prepare(
      "INSERT INTO item_purchases (match_id, timestamp, participant_id, item_id) VALUES (?, ?, ?, ?)",
    )
    .run("NA1_NEW", 20_000, ME, 2055);
  database
    .prepare(
      `INSERT INTO towers_destroyed (match_id, timestamp, team_id, lane, tower_type, x, y)
       VALUES (?, ?, ?, ?, ?, ?, ?)`,
    )
    .run("NA1_NEW", 700_000, 200, "BOT_LANE", "OUTER_TURRET", 13861, 4516);
  database.close();
  storeTimelineFeaturesFromPython(["NA1_NEW", "NA1_OLD", "NA1_FEW"]);
}

function storeTimelineFeaturesFromPython(matchIds: string[]) {
  const script = [
    "import storage.db as db",
    "from features.feature_builder import timeline_features",
    `db.open_connection(${JSON.stringify(dbPath)})`,
    `for match_id in ${JSON.stringify(matchIds)}:`,
    `    features = timeline_features(match_id, ${JSON.stringify(PUUID)})`,
    `    db.replace_features_and_rules(match_id, ${JSON.stringify(PUUID)}, features, [])`,
    "db.close_connection()",
  ].join("\n");
  execFileSync(
    "uv",
    ["run", "--project", repoRoot, "python", "-c", script],
    { cwd: repoRoot, stdio: "pipe" },
  );
}

beforeAll(() => {
  createDatabase();
});

afterAll(() => {
  rmSync(folder, { recursive: true, force: true });
});

describe("deathReview", () => {
  it("returns your deaths in order with the kill details", async () => {
    const { deathReview } = await import("./queries");
    const review = deathReview("NA1_NEW");

    expect(review?.timeline?.me).toBe(ME);
    expect(
      review?.timeline?.deaths.map((d) => [d.timestamp, d.assistingIds]),
    ).toEqual([
      [300_000, [4, 5]],
      [900_000, []],
    ]);
  });

  it("returns every player's position for every minute", async () => {
    const { deathReview } = await import("./queries");
    const frames = deathReview("NA1_NEW")?.timeline?.frames ?? [];

    expect(frames).toHaveLength(17);
    expect(frames[15][ALLY]).toEqual(FAR);
    expect(frames[15][ME]).toEqual(LANE);
  });

  it("returns each player's gold, level, health and speed for every minute", async () => {
    const { deathReview } = await import("./queries");
    const stats = deathReview("NA1_NEW")?.timeline?.stats ?? [];

    expect(stats).toHaveLength(17);
    expect(stats[15][ME]).toEqual({
      currentGold: 500,
      level: 6,
      health: 400,
      healthMax: 1000,
      moveSpeed: 345,
    });
  });

  it("returns your wards, item buys and the towers that fell", async () => {
    const { deathReview } = await import("./queries");
    const timeline = deathReview("NA1_NEW")?.timeline;

    expect(timeline?.wards).toEqual([
      { timestamp: 250_000, participantId: ME, wardType: "YELLOW_TRINKET" },
    ]);
    expect(timeline?.purchases).toEqual([
      { timestamp: 20_000, participantId: ME, itemId: 2055 },
    ]);
    expect(timeline?.towersDown).toEqual([
      {
        timestamp: 700_000,
        teamId: 200,
        lane: "BOT_LANE",
        towerType: "OUTER_TURRET",
        point: { x: 13861, y: 4516 },
      },
    ]);
  });

  it("compares your teammate habit after 14:00 with your best long game", async () => {
    const { deathReview } = await import("./queries");
    const review = deathReview("NA1_NEW");

    expect(review?.habit.thisGame).toBe(0);
    expect(review?.habit.best?.match.match_id).toBe("NA1_OLD");
    expect(review?.habit.best?.share).toBeCloseTo(1 / 3, 5);
  });

  it("has no timeline for a live-only game", async () => {
    const { deathReview } = await import("./queries");
    const review = deathReview("LIVE_1");

    expect(review?.match.match_id).toBe("LIVE_1");
    expect(review?.timeline).toBeNull();
  });

  it("returns null for a match that does not exist", async () => {
    const { deathReview } = await import("./queries");

    expect(deathReview("NA1_MISSING")).toBeNull();
  });
});

describe("coach tools", () => {
  it("lists your deaths in recent Riot games with the diagnosis, newest game first", async () => {
    const { myDeaths } = await import("./coach-tools");
    const deaths = myDeaths(10);

    expect(deaths.columns).toEqual([
      "game",
      "match_id",
      "died_at",
      "pattern",
      "region",
      "killer",
      "assists",
      "nearest_teammate_units",
    ]);
    expect(deaths.cells.map((row) => [row[1], row[2], row[5], row[6]])).toEqual([
      ["NA1_NEW", "5:00", "Diana", "2"],
      ["NA1_NEW", "15:00", "Diana", "0"],
    ]);
  });

  it("counts deaths by pattern and by killer so the coach never counts rows", async () => {
    const { myDeaths } = await import("./coach-tools");
    const { counts } = myDeaths(10);

    expect(counts.total).toBe(2);
    expect(counts.byKiller).toEqual({ Diana: 2 });
    expect(Object.values(counts.byPattern).reduce((a, b) => a + b, 0)).toBe(2);
  });

  it("only looks at as many recent games as asked", async () => {
    const { myDeaths } = await import("./coach-tools");
    expect(myDeaths(0).cells).toEqual([]);
  });

  it("reads a stored table with filters", async () => {
    const { readTable } = await import("./coach-tools");
    const result = readTable({
      table: "matches",
      columns: ["match_id", "deaths"],
      where: [{ column: "deaths", op: ">=", value: 4 }],
      orderBy: "deaths",
      descending: true,
    });

    expect("cells" in result && result.cells).toEqual([
      ["NA1_NEW", "11"],
      ["NA1_OLD", "4"],
    ]);
  });

  it("explains a bad column instead of running it", async () => {
    const { readTable } = await import("./coach-tools");
    const result = readTable({ table: "matches", columns: ["password"] });

    expect(result).toHaveProperty("error");
  });

  it("never sends a PUUID to the coach", async () => {
    const { readTable } = await import("./coach-tools");
    for (const table of ["matches", "match_participants", "features"]) {
      const result = readTable({ table });
      expect("columns" in result && result.columns).not.toContain("puuid");
    }
    expect(readTable({ table: "matches", columns: ["puuid"] })).toHaveProperty(
      "error",
    );
  });

  it("keeps the Riot ID table away from the coach", async () => {
    const { readTable, storedTablesText } = await import("./coach-tools");
    expect(readTable({ table: "accounts" })).toHaveProperty("error");
    expect(storedTablesText()).not.toContain("riot_id");
  });
});

describe("currentVerdict", () => {
  it("takes the main problem from how you died in recent Riot games", async () => {
    const { currentVerdict } = await import("./queries");
    const verdict = currentVerdict();

    expect(verdict?.totalDeaths).toBe(2);
    expect(verdict?.lastGameMatchId).toBe("NA1_NEW");
    expect(verdict?.games).toBe(3);
  });

  it("counts the same deaths as the death review draws from the timelines", async () => {
    const { currentVerdict, matchTimeline } = await import("./queries");
    const { deathView } = await import("./deaths");
    const { pickVerdict } = await import("./verdict");
    const newestFirst = ["NA1_NEW", "NA1_OLD", "NA1_FEW"].map((matchId) => {
      const timeline = matchTimeline(matchId)?.timeline;
      if (!timeline) throw new Error(`no timeline for ${matchId}`);
      const counts = { lane: 0, alone: 0, outnumbered: 0, teamfight: 0, even: 0 };
      for (const death of timeline.deaths) {
        const { pattern } = deathView(
          death,
          timeline.frames,
          timeline.participants,
          timeline.me,
        ).diagnosis;
        counts[pattern] += 1;
      }
      return { matchId, counts };
    });

    expect(currentVerdict()).toEqual(pickVerdict(newestFirst));
  });
});
