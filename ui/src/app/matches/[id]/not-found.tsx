import Link from "next/link";

export default function MatchNotFound() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <h1 className="text-2xl font-semibold text-balance">Match not found</h1>
      <p className="mt-2 max-w-prose text-muted-foreground">
        No stored game has this ID. It may be from another account, or the
        watcher has not saved it yet.
      </p>
      <Link
        href="/matches"
        className="mt-4 inline-flex min-h-6 items-center text-primary underline-offset-4 hover:underline pointer-coarse:min-h-11"
      >
        See all matches
      </Link>
    </div>
  );
}
