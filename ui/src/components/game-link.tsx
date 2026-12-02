import Link from "next/link";
import { dateText, matchResult, resultText } from "@/lib/format";

export function GameLink({
  prefix,
  matchId,
  champion,
  win,
  date,
}: {
  prefix: string;
  matchId: string | null;
  champion: string | null;
  win: number | null;
  date: number | null;
}) {
  if (matchId === null) return null;
  if (champion === null || date === null) {
    return (
      <span className="text-muted-foreground">
        {prefix}: <span className="font-mono">{matchId}</span>
      </span>
    );
  }
  return (
    <Link
      href={`/matches/${matchId}`}
      className="inline-flex min-h-6 items-center text-primary pointer-coarse:min-h-11 underline-offset-4 hover:underline"
    >
      {prefix}: {champion} {resultText(matchResult(win)).toLowerCase()},{" "}
      {dateText(date)}
    </Link>
  );
}
