"use client";

import { useEffect, useState } from "react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";
import { type SummaryState, summaryState } from "@/lib/patterns-state";

export function PatternSummary() {
  const [state, setState] = useState<SummaryState>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/patterns", { signal: controller.signal })
      .then(async (response) => {
        const body = (await response.json()) as { summary?: string | null; error?: string };
        setState(summaryState(response.ok, response.status, body));
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setState({ kind: "failed", message: String(error) });
      });
    return () => controller.abort();
  }, []);

  if (state.kind === "loading") {
    return (
      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <Spinner /> Writing the coaching summary
      </p>
    );
  }
  if (state.kind === "failed") {
    return (
      <Alert variant="destructive">
        <AlertTitle>The coaching summary did not load</AlertTitle>
        <AlertDescription>{state.message}</AlertDescription>
      </Alert>
    );
  }
  if (state.kind === "empty") return null;
  return <p className="max-w-prose leading-relaxed text-pretty">{state.text}</p>;
}
