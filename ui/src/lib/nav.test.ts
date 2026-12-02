import { describe, expect, it } from "vitest";
import { currentState } from "./nav";

describe("currentState", () => {
  it("marks the exact page", () => {
    expect(currentState("/matches", "/matches")).toBe("page");
    expect(currentState("/", "/")).toBe("page");
  });

  it("marks the section while on a page inside it", () => {
    expect(currentState("/matches/NA1_1", "/matches")).toBe("true");
  });

  it("never marks overview for another page", () => {
    expect(currentState("/matches", "/")).toBeUndefined();
  });

  it("does not match a page that only shares a prefix", () => {
    expect(currentState("/matchesextra", "/matches")).toBeUndefined();
    expect(currentState("/drills", "/matches")).toBeUndefined();
  });
});
