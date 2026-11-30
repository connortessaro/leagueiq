"use client";

import { useEffect, useState } from "react";
import { RepeatedRule } from "@/lib/patterns";

type PatternsResponse = { summary: string | null; rules: RepeatedRule[] };

export default function PatternsPage() {
  const [data, setData] = useState<PatternsResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch("/api/patterns")
      .then((r) => r.json())
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <main className="p-8 text-neutral-500">Reading games...</main>;
  }

  return (
    <main className="mx-auto max-w-3xl p-8">
      <h1 className="text-2xl font-semibold">Patterns</h1>
      <p className="mt-2 text-sm text-neutral-500">
        Rules that fired in at least two of your last ten games, severity 3+.
      </p>
      {data?.summary ? (
        <div className="mt-6 rounded-lg border p-4 leading-relaxed">
          {data.summary}
        </div>
      ) : (
        <p className="mt-6 text-neutral-500">
          No repeating problems. Keep playing.
        </p>
      )}
      <ul className="mt-6 space-y-1 text-sm">
        {data?.rules.map((rule) => (
          <li key={rule.rule_name} className="text-neutral-400">
            <span className="text-neutral-200">{rule.rule_name}</span> — fired
            in {rule.games} games, severity {rule.severity}
          </li>
        ))}
      </ul>
      <a href="/" className="mt-8 inline-block text-sm underline">
        back
      </a>
    </main>
  );
}
