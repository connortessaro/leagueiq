import { describe, expect, it } from "vitest";
import {
  deathsPer10,
  drillStatus,
  durationText,
  findCaptureSession,
  gameStartMs,
  kdaText,
  matchResult,
  dateText,
  relativeText,
  ruleSection,
  severityLevel,
  signedNumber,
  wholeNumber,
  percentText,
  compactNumber,
  kdaRatio,
  resultText,
  severityText,
  drillStatusText,
  roleText,
} from "./format";

describe("matchResult", () => {
  it("reads 1 and true as a victory", () => {
    expect(matchResult(1)).toBe("victory");
    expect(matchResult(true)).toBe("victory");
  });

  it("reads 0 and false as a defeat", () => {
    expect(matchResult(0)).toBe("defeat");
    expect(matchResult(false)).toBe("defeat");
  });

  it("reads a missing result as unknown", () => {
    expect(matchResult(null)).toBe("unknown");
    expect(matchResult(undefined)).toBe("unknown");
  });
});

describe("kdaText and durationText", () => {
  it("joins kills, deaths and assists", () => {
    expect(kdaText(5, 11, 4)).toBe("5/11/4");
  });

  it("formats seconds as minutes and padded seconds", () => {
    expect(durationText(2275)).toBe("37:55");
    expect(durationText(905)).toBe("15:05");
  });
});

describe("deathsPer10", () => {
  it("matches the engine's deaths_per_10_min", () => {
    expect(deathsPer10(11, 2275)).toBeCloseTo(2.9, 2);
  });

  it("is null without a duration", () => {
    expect(deathsPer10(3, 0)).toBeNull();
  });
});

describe("severityLevel", () => {
  it("maps the engine's 1 to 5 scale to three levels", () => {
    expect([1, 2, 3, 4, 5].map(severityLevel)).toEqual([
      "good",
      "good",
      "watch",
      "problem",
      "problem",
    ]);
  });
});

describe("ruleSection", () => {
  it("puts rules in the same sections as the Python report", () => {
    expect(ruleSection("Early Death")).toBe("Early Game");
    expect(ruleSection("Decent Early XP")).toBe("Early Game");
    expect(ruleSection("Slight Gold Deficit")).toBe("Economy");
    expect(ruleSection("Good Gold Income")).toBe("Economy");
    expect(ruleSection("Good Dragon Participation")).toBe("Objectives");
    expect(ruleSection("Below Average Damage Output")).toBe("Combat");
    expect(ruleSection("Poor Kill Participation")).toBe("Combat");
    expect(ruleSection("Poor Vision Control")).toBe("Vision");
    expect(ruleSection("Many Deaths")).toBe("Survival");
    expect(ruleSection("Something New")).toBe("Other");
  });
});

describe("drillStatus", () => {
  it("knows every status the watcher writes", () => {
    expect(drillStatus("open")).toBe("open");
    expect(drillStatus("accomplished")).toBe("accomplished");
    expect(drillStatus("not_accomplished")).toBe("not_accomplished");
    expect(drillStatus("unknown")).toBe("unknown");
    expect(drillStatus("anything else")).toBe("unknown");
  });
});

describe("findCaptureSession", () => {
  const riotStart = 1_796_158_656_996;

  it("picks the capture that started within 5 minutes of a Riot game", () => {
    const sessions = [riotStart - 60 * 60_000, riotStart + 28_334];
    expect(findCaptureSession(sessions, riotStart)).toBe(riotStart + 28_334);
  });

  it("picks the closest capture when two started together", () => {
    const sessions = [riotStart + 31_124, riotStart + 28_334];
    expect(findCaptureSession(sessions, riotStart)).toBe(riotStart + 28_334);
  });

  it("returns null when no capture is close", () => {
    expect(findCaptureSession([riotStart + 6 * 60_000], riotStart)).toBeNull();
  });

  it("starts a Riot game at match_date and a live game at its end minus its length", () => {
    expect(gameStartMs("NA1_1", riotStart, 2275)).toBe(riotStart);
    expect(gameStartMs("LIVE_9", riotStart + 2275_000, 2275)).toBe(riotStart);
  });
});

describe("dateText and relativeText", () => {
  const now = Date.UTC(2026, 11, 2, 12, 0, 0);

  it("formats a date in a fixed locale and time zone", () => {
    expect(dateText(Date.UTC(2026, 11, 1, 20, 57, 0), "America/New_York")).toBe(
      "Dec 1, 3:57 PM",
    );
  });

  it("says how long ago in words", () => {
    expect(relativeText(now - 9 * 3600_000, now)).toBe("9 hours ago");
    expect(relativeText(now - 2 * 86_400_000, now)).toBe("2 days ago");
    expect(relativeText(now - 30_000, now)).toBe("now");
  });
});

describe("number formats", () => {
  it("signs a number with a plus or a true minus sign", () => {
    expect(signedNumber(-599)).toBe("−599");
    expect(signedNumber(1671)).toBe("+1,671");
    expect(signedNumber(0.4)).toBe("0");
  });

  it("rounds whole numbers, percents and large totals", () => {
    expect(wholeNumber(432.37)).toBe("432");
    expect(wholeNumber(14373)).toBe("14,373");
    expect(percentText(0.2903)).toBe("29%");
    expect(compactNumber(16394)).toBe("16.4k");
    expect(compactNumber(950)).toBe("950");
  });

  it("divides kills plus assists by deaths, counting zero deaths as one", () => {
    expect(kdaRatio(5, 11, 4)).toBe("0.82");
    expect(kdaRatio(8, 0, 3)).toBe("11.00");
  });
});

describe("status words", () => {
  it("has one word for each result, severity level and drill status", () => {
    expect(resultText("victory")).not.toBe(resultText("defeat"));
    expect(new Set([1, 3, 4].map(severityText)).size).toBe(3);
    expect(severityText(5)).toBe(severityText(4));
    expect(drillStatusText("something else")).toBe(drillStatusText("unknown"));
  });

  it("names the two roles the watcher stores and nothing for others", () => {
    expect(roleText("CARRY")).not.toBeNull();
    expect(roleText("SUPPORT")).not.toBeNull();
    expect(roleText("NONE")).toBeNull();
    expect(roleText(null)).toBeNull();
  });
});
