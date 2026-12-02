import Link from "next/link";
import { cn } from "cn";

export function DeathReviewLink({
  matchId,
  deaths,
  className,
}: {
  matchId: string;
  deaths: number;
  className?: string;
}) {
  if (deaths === 0 || matchId.startsWith("LIVE_")) return null;
  return (
    <Link
      href={`/matches/${matchId}/deaths`}
      className={cn(
        "inline-flex min-h-6 items-center text-primary underline-offset-4 hover:underline pointer-coarse:min-h-11",
        className,
      )}
    >
      {`Review your ${deaths} ${deaths === 1 ? "death" : "deaths"}`}
    </Link>
  );
}
