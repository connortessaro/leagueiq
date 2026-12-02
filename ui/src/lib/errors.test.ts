import { describe, expect, it } from "vitest";
import { errorDigest } from "./errors";

describe("errorDigest", () => {
  it("reads the digest a server error carries", () => {
    const error = Object.assign(new Error("hidden"), { digest: "2421318462" });
    expect(errorDigest(error)).toBe("2421318462");
  });

  it("is null for an error without one, or a thrown value that is not an Error", () => {
    expect(errorDigest(new Error("plain"))).toBeNull();
    expect(errorDigest("text")).toBeNull();
    expect(errorDigest({ digest: "not an error" })).toBeNull();
  });
});
