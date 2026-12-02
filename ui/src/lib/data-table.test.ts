import { describe, expect, it } from "vitest";
import { cellText, tableData, tableState } from "./data-table";

const zone = "America/New_York";

describe("cellText", () => {
  it("formats match_date from milliseconds and created_at from seconds", () => {
    const moment = Date.UTC(2026, 11, 1, 20, 57, 0);
    expect(cellText("match_date", moment, zone)).toBe("Dec 1, 3:57 PM");
    expect(cellText("created_at", moment / 1000, zone)).toBe("Dec 1, 3:57 PM");
  });

  it("writes win as a word and booleans as yes or no", () => {
    expect(cellText("win", 1)).toBe("Win");
    expect(cellText("win", 0)).toBe("Loss");
    expect(cellText("anything", true)).toBe("Yes");
    expect(cellText("anything", false)).toBe("No");
  });

  it("keeps whole numbers and cuts decimals to three places", () => {
    expect(cellText("kills", 11)).toBe("11");
    expect(cellText("feature_value", 0.290322580645)).toBe("0.29");
    expect(cellText("feature_value", 432.3692307)).toBe("432.369");
  });

  it("returns null for a missing value", () => {
    expect(cellText("checked_match_id", null)).toBeNull();
  });
});

describe("tableState", () => {
  const data = { columns: ["kills"], numeric: [true], cells: [["5"]] };

  it("is ready when the response is ok and has a table", () => {
    expect(tableState(true, 200, data)).toEqual({ kind: "ready", data });
  });

  it("fails with the server's error, or the status when there is none", () => {
    expect(tableState(false, 400, { error: "unknown table" })).toEqual({
      kind: "failed",
      message: "unknown table",
    });
    expect(tableState(false, 500, {})).toEqual({
      kind: "failed",
      message: "HTTP 500",
    });
  });

  it("fails when an ok response has no table", () => {
    expect(tableState(true, 200, {}).kind).toBe("failed");
  });
});

describe("tableData", () => {
  it("lists columns, marks the number columns and formats each cell", () => {
    const data = tableData(
      [
        { match_id: "NA1_1", kills: 5, win: 0, created_at: null },
        { match_id: "NA1_2", kills: null, win: 1, created_at: null },
      ],
      zone,
    );
    expect(data.columns).toEqual(["match_id", "kills", "win", "created_at"]);
    expect(data.numeric).toEqual([false, true, false, false]);
    expect(data.cells).toEqual([
      ["NA1_1", "5", "Loss", null],
      ["NA1_2", null, "Win", null],
    ]);
  });

  it("has no columns for an empty table", () => {
    expect(tableData([])).toEqual({ columns: [], numeric: [], cells: [] });
  });
});
