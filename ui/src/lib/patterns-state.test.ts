import { describe, expect, it } from "vitest";
import { summaryState } from "./patterns-state";

describe("summaryState", () => {
  it("shows the summary when the server wrote one", () => {
    expect(summaryState(true, 200, { summary: "Die less." })).toEqual({
      kind: "ready",
      text: "Die less.",
    });
  });

  it("shows nothing to summarize for an ok reply without a summary", () => {
    expect(summaryState(true, 200, { summary: null })).toEqual({ kind: "empty" });
  });

  it("shows the server error when the model call failed", () => {
    expect(summaryState(false, 502, { summary: null, error: "gateway down" })).toEqual({
      kind: "failed",
      message: "gateway down",
    });
  });

  it("falls back to the status code", () => {
    expect(summaryState(false, 500, {})).toEqual({ kind: "failed", message: "HTTP 500" });
  });
});
