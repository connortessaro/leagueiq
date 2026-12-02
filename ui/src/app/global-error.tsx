"use client";

import { errorDigest } from "@/lib/errors";
import "./globals.css";

export default function GlobalError({
  error,
  retry,
}: {
  error: unknown;
  retry: () => void;
}) {
  const digest = errorDigest(error);
  return (
    <html lang="en" className="dark">
      <body className="min-h-dvh bg-background font-sans text-foreground">
        <title>LeagueIQ did not load</title>
        <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
          <div
            role="alert"
            className="max-w-prose rounded-xl border border-destructive/35 bg-card p-4"
          >
            <h1 className="text-2xl font-semibold text-balance">
              LeagueIQ did not load
            </h1>
            <p className="mt-2 text-pretty text-muted-foreground">
              {digest
                ? `The server logged the error under reference ${digest}.`
                : "Something went wrong before the page could draw."}
            </p>
          </div>
          <button
            type="button"
            onClick={() => retry()}
            className="mt-4 inline-flex min-h-9 items-center rounded-lg bg-primary px-3 text-sm font-medium text-primary-foreground pointer-coarse:min-h-11"
          >
            Try again
          </button>
        </div>
      </body>
    </html>
  );
}
