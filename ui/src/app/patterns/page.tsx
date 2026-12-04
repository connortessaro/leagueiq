import type { Metadata } from "next";
import { connection } from "next/server";
import { PatternSummary } from "@/components/patterns/pattern-summary";
import { SeverityBadge } from "@/components/status-badges";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ruleSection } from "@/lib/format";
import { PATTERNS } from "@/lib/deaths";
import { repeatedRules } from "@/lib/patterns";
import { currentVerdict } from "@/lib/queries";
import { verdictText } from "@/lib/verdict";

export const metadata: Metadata = { title: "Patterns" };

export default async function PatternsPage() {
  await connection();
  const rules = repeatedRules();
  const verdict = currentVerdict();

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <h1 className="text-2xl font-semibold text-balance">Patterns</h1>
      {verdict && (
        <section
          aria-labelledby="main-problem"
          className="mt-4 max-w-prose rounded-xl border bg-card p-4"
        >
          <h2 id="main-problem" className="text-sm text-muted-foreground">
            Main problem
          </h2>
          <p className="mt-1 text-lg font-medium text-pretty">
            {verdictText(verdict)}
          </p>
          <p className="mt-1 text-pretty">{PATTERNS[verdict.pattern].rule}</p>
        </section>
      )}
      <p className="mt-4 max-w-prose text-muted-foreground">
        Below: problems the game report flagged as serious in at least two of
        your last ten games.
      </p>

      {rules.length === 0 ? (
        <p className="mt-6 max-w-prose text-muted-foreground">
          No rule repeated in your last ten games.
        </p>
      ) : (
        <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <section aria-labelledby="repeated">
            <h2 id="repeated" className="text-xl font-semibold text-balance">
              Repeated rules
            </h2>
            <ol role="list" className="mt-3 divide-y rounded-xl border bg-card">
              {rules.map((rule) => (
                <li
                  key={rule.rule_name}
                  className="flex items-center gap-3 p-4"
                >
                  <SeverityBadge severity={rule.severity} />
                  <div className="min-w-0 flex-1">
                    <h3 className="font-medium text-balance">
                      {rule.rule_name}
                    </h3>
                    <p className="text-xs text-muted-foreground">
                      {ruleSection(rule.rule_name)}
                    </p>
                  </div>
                  <p className="text-right text-sm text-muted-foreground">
                    <span className="stat-number text-xl text-foreground">
                      {rule.games}
                    </span>{" "}
                    games
                  </p>
                </li>
              ))}
            </ol>
          </section>

          <Card className="self-start">
            <CardHeader>
              <CardTitle>
                <h2>Coaching summary</h2>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <PatternSummary />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
