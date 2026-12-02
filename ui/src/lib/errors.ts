export function errorDigest(error: unknown): string | null {
  if (
    error instanceof Error &&
    "digest" in error &&
    typeof error.digest === "string"
  ) {
    return error.digest;
  }
  return null;
}
