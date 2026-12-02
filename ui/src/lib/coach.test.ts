import { describe, expect, it } from "vitest";
import { toolLabel } from "./coach";

describe("toolLabel", () => {
  it("counts matches and reviews by their own name", () => {
    expect(toolLabel("recent_matches", [{}, {}, {}])).toBe("Read 3 matches");
    expect(toolLabel("past_reviews", [{}])).toBe("Read 1 review");
  });

  it("names the drill instead of counting it", () => {
    expect(toolLabel("current_focus", [{ rule_name: "Many Deaths" }])).toBe(
      "Read current drill",
    );
    expect(toolLabel("current_focus", [])).toBe("No open drill");
  });

  it("waits while the tool has no output", () => {
    expect(toolLabel("recent_matches", undefined)).toBe("Reading matches");
  });

  it("falls back to the tool name", () => {
    expect(toolLabel("something_new", [])).toBe("Used something_new");
  });
});
