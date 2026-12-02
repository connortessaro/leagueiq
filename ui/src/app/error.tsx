"use client";

import { errorDigest } from "@/lib/errors";
import { Button } from "@/components/ui/button";

export default function PageError({
  error,
  retry,
}: {
  error: unknown;
  retry: () => void;
}) {
  const digest = errorDigest(error);
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <div
        role="alert"
        className="max-w-prose rounded-xl border border-destructive/35 bg-card p-4"
      >
        <h1 className="text-2xl font-semibold text-balance">
          This page did not load
        </h1>
        <p className="mt-2 text-pretty text-muted-foreground">
          {digest
            ? `The server logged the error under reference ${digest}.`
            : "Something went wrong while reading your games."}
        </p>
      </div>
      <Button className="mt-4" onClick={() => retry()}>
        Try again
      </Button>
    </div>
  );
}
