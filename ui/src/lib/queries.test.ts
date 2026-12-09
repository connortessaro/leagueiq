import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import Database from "better-sqlite3";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { GET as getStoredTable } from "@/app/api/data/[table]/route";
import { STORED_TABLES } from "@/lib/data-table";

const repoRoot = path.resolve(__dirname, "../../..");
const folder = mkdtempSync(path.join(tmpdir(), "leagueiq-ui-"));
const dbPath = path.join(folder, "test.db");
process.env.LEAGUEIQ_DB_PATH = dbPath;

const RIOT_START = 1_796_158_656_996;
const PUUID = "riot-puuid";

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
  database
    .prepare("INSERT INTO accounts (puuid, riot_id, tag_line) VALUES (?, ?, ?)")
    .run(PUUID, "me", "1103");
  const match = database.prepare(
    `INSERT INTO matches (match_id, puuid, match_date, game_duration, champion_name,
       kills, deaths, assists, win, vision_score, game_cs_per_minute, gold_diff_at_15,
       xp_at_10, cs_at_10, gold_at_10, lane_minions_killed, jungle_minions_killed,
       kill_participation, total_damage_dealt_to_champions, gold_earned)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
  );
  match.run(
    "NA1_OLD",
    PUUID,
    RIOT_START - 86_400_000,
    1800,
    "Jhin",
    17,
    4,
    16,
    1,
    40,
    6.9,
    1671,
    3891,
    76,
    3481,
    200,
    8,
    0.62,
    59654,
    24595,
  );
  match.run(
    "NA1_NEW",
    PUUID,
    RIOT_START,
    2275,
    "Jhin",
    5,
    11,
    4,
    0,
    21,
    5.83,
    -599,
    3065,
    67,
    3095,
    220,
    1,
    0.29,
    16394,
    14373,
  );
  const rule = database.prepare(
    "INSERT INTO match_rules (match_id, puuid, rule_name, severity) VALUES (?, ?, ?, ?)",
  );
  rule.run("NA1_NEW", PUUID, "Many Deaths", 4);
  rule.run("NA1_NEW", PUUID, "Good Gold Income", 2);
  rule.run("NA1_NEW", PUUID, "Early Death", 3);
  const feature = database.prepare(
    "INSERT INTO features (match_id, puuid, feature_name, feature_value) VALUES (?, ?, ?, ?)",
  );
  feature.run("NA1_NEW", PUUID, "damage_per_min", 432.37);
  feature.run("NA1_NEW", PUUID, "dragon_participation", 1);
  feature.run("NA1_NEW", PUUID, "dragon_participation", 1);
  const drill = database.prepare(
    `INSERT INTO focus_items (match_id, rule_name, text, status, checked_match_id, created_at)
     VALUES (?, ?, ?, ?, ?, ?)`,
  );
  drill.run(
    "NA1_OLD",
    "Poor Early XP",
    "stay in XP range",
    "not_accomplished",
    "NA1_NEW",
    100,
  );
  drill.run(
    "NA1_NEW",
    "Below Average Damage Output",
    "land full rotations",
    "open",
    null,
    200,
  );
  database
    .prepare(
      `INSERT INTO reviews (match_id, review, focus_rule, focus_text, coach_lines, created_at)
       VALUES (?, ?, ?, ?, ?, ?)`,
    )
    .run(
      "NA1_NEW",
      "11 deaths cut every fight short.",
      "Below Average Damage Output",
      "land full rotations",
      "",
      300,
    );
  const mark = database.prepare(
    `INSERT INTO capture_marks (session_key, bucket, puuid, game_time, level, cs, gold, kills,
       deaths, assists, opponent_gold, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
  );
  const session = String(RIOT_START + 28_334);
  mark.run(session, 0, "local:me#1", 5, 1, 0, null, 0, 0, 0, null, 1);
  mark.run(session, 1, "local:me#1", 35, 1, 0, null, 0, 1, 0, null, 1);
  mark.run(
    String(RIOT_START - 86_400_000 + 10_000_000),
    0,
    "local:me#1",
    5,
    1,
    0,
    null,
    0,
    0,
    0,
    null,
    1,
  );
  database.close();
}

beforeAll(() => {
  createDatabase();
});

afterAll(() => {
  rmSync(folder, { recursive: true, force: true });
});

describe("queries", () => {
  it("lists matches newest first with a result", async () => {
    const { recentMatches } = await import("./queries");
    const matches = recentMatches(10);
    expect(matches.map((m) => m.match_id)).toEqual(["NA1_NEW", "NA1_OLD"]);
    expect(matches.map((m) => m.result)).toEqual(["defeat", "victory"]);
  });

  it("returns one match with its rules worst first and its capture marks", async () => {
    const { matchDetail } = await import("./queries");
    const detail = matchDetail("NA1_NEW");
    expect(detail?.rules.map((r) => r.rule_name)).toEqual([
      "Many Deaths",
      "Early Death",
      "Good Gold Income",
    ]);
    expect(detail?.marks.map((m) => m.bucket)).toEqual([0, 1]);
    expect(detail?.review?.review).toBe("11 deaths cut every fight short.");
  });

  it("adds up repeated features the way the rules engine counts them", async () => {
    const { matchDetail } = await import("./queries");
    expect(matchDetail("NA1_NEW")?.features).toEqual({
      damage_per_min: 432.37,
      dragon_participation: 2,
    });
    expect(matchDetail("NA1_OLD")?.features).toEqual({});
  });

  it("lists the drill set from a game and the drill graded in it", async () => {
    const { matchDetail } = await import("./queries");
    const detail = matchDetail("NA1_NEW");
    expect(detail?.drillsSet.map((d) => d.rule_name)).toEqual([
      "Below Average Damage Output",
    ]);
    expect(detail?.drillsGraded.map((d) => d.rule_name)).toEqual([
      "Poor Early XP",
    ]);
    expect(detail?.drillsGraded[0].source_win).toBe(1);
    expect(detail?.drillsGraded[0].checked_win).toBe(0);
  });

  it("returns no marks when no capture started near the game", async () => {
    const { matchDetail } = await import("./queries");
    expect(matchDetail("NA1_OLD")?.marks).toEqual([]);
  });

  it("returns null for a match that does not exist", async () => {
    const { matchDetail } = await import("./queries");
    expect(matchDetail("NA1_MISSING")).toBeNull();
  });

  it("finds the open drill and the drill history newest first", async () => {
    const { drillHistory, openDrill } = await import("./queries");
    expect(openDrill()?.rule_name).toBe("Below Average Damage Output");
    expect(drillHistory().map((d) => d.status)).toEqual([
      "open",
      "not_accomplished",
    ]);
  });

  it("builds trend points oldest first with deaths per 10 minutes", async () => {
    const { trendSeries } = await import("./queries");
    const points = trendSeries(10);
    expect(points.map((p) => p.match_id)).toEqual(["NA1_OLD", "NA1_NEW"]);
    expect(points[1].deaths_per_10).toBeCloseTo(2.9, 2);
  });

  it("opens every table of the raw data tab in a new database", async () => {
    const statuses = await Promise.all(
      STORED_TABLES.map(async (table) => {
        const response = await getStoredTable(
          new Request(`http://localhost/api/data/${table}`),
          { params: Promise.resolve({ table }) },
        );
        return { table, status: response.status };
      }),
    );
    expect(statuses.filter(({ status }) => status !== 200)).toEqual([]);
  });
});
