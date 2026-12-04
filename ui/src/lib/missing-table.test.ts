import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import Database from "better-sqlite3";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

const folder = mkdtempSync(path.join(tmpdir(), "leagueiq-ui-old-"));
const dbPath = path.join(folder, "old.db");
process.env.LEAGUEIQ_DB_PATH = dbPath;

function createDatabaseWithoutFrames() {
  const database = new Database(dbPath);
  database.exec(
    "CREATE TABLE matches (match_id TEXT PRIMARY KEY, champion_name TEXT, deaths INTEGER)",
  );
  database
    .prepare("INSERT INTO matches (match_id, champion_name, deaths) VALUES (?, ?, ?)")
    .run("NA1_1", "Jhin", 4);
  database.close();
}

beforeAll(createDatabaseWithoutFrames);

afterAll(async () => {
  const { getDb } = await import("./db");
  getDb().close();
  rmSync(folder, { recursive: true, force: true });
});

async function getStoredTable(table: string) {
  const { GET } = await import("@/app/api/data/[table]/route");
  return GET(new Request(`http://localhost/api/data/${table}`), {
    params: Promise.resolve({ table }),
  });
}

describe("a table the database does not have yet", () => {
  it("explains it to the coach instead of running broken SQL", async () => {
    const { readTable } = await import("./coach-tools");
    expect(readTable({ table: "participant_frames" })).toHaveProperty("error");
  });

  it("is left out of the tables the coach is told about", async () => {
    const { storedTablesText } = await import("./coach-tools");
    const text = storedTablesText();
    expect(text).toContain("matches(match_id, champion_name, deaths)");
    expect(text).not.toContain("participant_frames");
  });

  it("answers the raw data tab with a JSON error", async () => {
    const response = await getStoredTable("participant_frames");
    expect(response.status).toBe(404);
    expect(await response.json()).toHaveProperty("error");
  });

  it("still reads a table that is stored", async () => {
    const response = await getStoredTable("matches");
    expect(response.status).toBe(200);
    expect(await response.json()).toMatchObject({
      table: "matches",
      columns: ["match_id", "champion_name", "deaths"],
      cells: [["NA1_1", "Jhin", "4"]],
    });
  });
});
