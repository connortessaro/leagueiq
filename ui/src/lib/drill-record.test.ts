import { describe, expect, it } from "vitest";
import { drillRecords } from "./drill-record";
import type { DrillRow } from "./queries";

let nextId = 1;

function drill(rule_name: string, status: string): DrillRow {
  const id = nextId;
  nextId += 1;
  return {
    id,
    match_id: `NA1_${id}`,
    rule_name,
    text: `${rule_name} text`,
    status,
    checked_match_id: status === "open" ? null : `NA1_${id + 1}`,
    created_at: id,
    source_champion: null,
    source_win: null,
    source_date: null,
    checked_champion: null,
    checked_win: null,
    checked_date: null,
  };
}

describe("drillRecords", () => {
  it("groups the same drill set game after game into one record", () => {
    const newestFirst = [
      drill("Outnumbered: 2+ deaths", "open"),
      drill("Outnumbered: 2+ deaths", "unknown"),
      drill("Outnumbered: 2+ deaths", "not_accomplished"),
      drill("Outnumbered: 2+ deaths", "accomplished"),
      drill("Poor Early CS", "accomplished"),
      drill("Outnumbered: 2+ deaths", "not_accomplished"),
    ];

    const records = drillRecords(newestFirst);

    expect(
      records.map((record) => ({
        ruleName: record.ruleName,
        passed: record.passed,
        graded: record.graded,
        notGraded: record.notGraded,
        drills: record.drills.length,
        status: record.latest.status,
      })),
    ).toEqual([
      {
        ruleName: "Outnumbered: 2+ deaths",
        passed: 1,
        graded: 2,
        notGraded: 1,
        drills: 4,
        status: "open",
      },
      {
        ruleName: "Poor Early CS",
        passed: 1,
        graded: 1,
        notGraded: 0,
        drills: 1,
        status: "accomplished",
      },
      {
        ruleName: "Outnumbered: 2+ deaths",
        passed: 0,
        graded: 1,
        notGraded: 0,
        drills: 1,
        status: "not_accomplished",
      },
    ]);
  });

  it("has no records without drills", () => {
    expect(drillRecords([])).toEqual([]);
  });
});
