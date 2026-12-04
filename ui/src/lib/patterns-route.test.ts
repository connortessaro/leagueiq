import { afterEach, describe, expect, it, vi } from "vitest";

const FAKE_KEY_TAIL = "sk-...abcd";

vi.mock("ai", () => ({
  generateText: vi.fn(async () => {
    throw new Error(`Incorrect API key provided: ${FAKE_KEY_TAIL}`);
  }),
}));

vi.mock("@/lib/patterns", () => ({
  repeatedRules: () => [{ rule_name: "low_vision", games: 3, severity: 4 }],
}));

vi.mock("@/lib/queries", () => ({
  currentVerdict: () => null,
}));

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the patterns summary when the model call fails", () => {
  it("keeps the provider error, and any key in it, out of the browser", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const { GET } = await import("@/app/api/patterns/route");

    const response = await GET(new Request("http://localhost/api/patterns"));
    const body = await response.text();

    expect(response.status).toBe(502);
    expect(body).not.toContain(FAKE_KEY_TAIL);
    expect(JSON.parse(body)).toHaveProperty("error");
  });

  it("writes the real error to the server log", async () => {
    const log = vi.spyOn(console, "error").mockImplementation(() => {});
    const { GET } = await import("@/app/api/patterns/route");

    await GET(new Request("http://localhost/api/patterns"));

    expect(String(log.mock.calls.flat())).toContain(FAKE_KEY_TAIL);
  });
});
