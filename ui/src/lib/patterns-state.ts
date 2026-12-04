export type SummaryState =
  | { kind: "loading" }
  | { kind: "empty" }
  | { kind: "ready"; text: string }
  | { kind: "failed"; message: string };

export function summaryState(
  ok: boolean,
  status: number,
  body: { summary?: string | null; error?: string },
): SummaryState {
  if (!ok) return { kind: "failed", message: body.error ?? `HTTP ${status}` };
  if (!body.summary) return { kind: "empty" };
  return { kind: "ready", text: body.summary };
}
