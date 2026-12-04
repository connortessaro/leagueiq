import { describe, expect, it } from "vitest";
import { MAX_QUERY_ROWS, buildQuery } from "./table-query";

const TABLES = ["matches", "champion_kills"] as const;
const COLUMNS = ["match_id", "champion_name", "deaths", "win"];

describe("buildQuery", () => {
  it("reads only the known columns, newest rows first, by default", () => {
    expect(buildQuery({ table: "matches" }, COLUMNS, TABLES)).toEqual({
      sql: "SELECT match_id, champion_name, deaths, win FROM matches ORDER BY rowid DESC LIMIT ?",
      params: [MAX_QUERY_ROWS],
    });
  });

  it("passes filter values as parameters, never as SQL text", () => {
    const query = buildQuery(
      {
        table: "matches",
        columns: ["match_id", "deaths"],
        where: [
          { column: "champion_name", op: "=", value: "Jhin' OR 1=1 --" },
          { column: "deaths", op: ">=", value: 8 },
        ],
        orderBy: "deaths",
        descending: true,
        limit: 5,
      },
      COLUMNS,
      TABLES,
    );
    expect(query).toEqual({
      sql: "SELECT match_id, deaths FROM matches WHERE champion_name = ? AND deaths >= ? ORDER BY deaths DESC LIMIT ?",
      params: ["Jhin' OR 1=1 --", 8, 5],
    });
  });

  it("expands an in filter into one parameter per value", () => {
    const query = buildQuery(
      {
        table: "matches",
        where: [{ column: "match_id", op: "in", value: ["NA1_1", "NA1_2"] }],
      },
      COLUMNS,
      TABLES,
    );
    expect(query).toEqual({
      sql: "SELECT match_id, champion_name, deaths, win FROM matches WHERE match_id IN (?, ?) ORDER BY rowid DESC LIMIT ?",
      params: ["NA1_1", "NA1_2", MAX_QUERY_ROWS],
    });
  });

  it("never returns more than the row cap", () => {
    const query = buildQuery({ table: "matches", limit: 10_000 }, COLUMNS, TABLES);
    expect("params" in query && query.params.at(-1)).toBe(MAX_QUERY_ROWS);
  });

  it("refuses a table that is not stored", () => {
    expect(buildQuery({ table: "sqlite_master" }, COLUMNS, TABLES)).toHaveProperty("error");
  });

  it("refuses a known table that has no columns in this database", () => {
    const query = buildQuery({ table: "champion_kills" }, [], TABLES);
    expect(query).not.toHaveProperty("sql");
    expect(query).toHaveProperty("error");
  });

  it("refuses a column the table does not have, wherever it appears", () => {
    const bad = "deaths; DROP TABLE matches";
    expect(buildQuery({ table: "matches", columns: [bad] }, COLUMNS, TABLES)).toHaveProperty("error");
    expect(
      buildQuery({ table: "matches", where: [{ column: bad, op: "=", value: 1 }] }, COLUMNS, TABLES),
    ).toHaveProperty("error");
    expect(buildQuery({ table: "matches", orderBy: bad }, COLUMNS, TABLES)).toHaveProperty("error");
  });

  it("refuses an in filter without a list, and a list with a plain filter", () => {
    expect(
      buildQuery({ table: "matches", where: [{ column: "deaths", op: "in", value: 3 }] }, COLUMNS, TABLES),
    ).toHaveProperty("error");
    expect(
      buildQuery({ table: "matches", where: [{ column: "deaths", op: "=", value: [3] }] }, COLUMNS, TABLES),
    ).toHaveProperty("error");
  });
});
