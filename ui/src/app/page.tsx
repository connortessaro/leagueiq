import Link from "next/link";

export default function Home() {
  return (
    <main className="mx-auto max-w-3xl p-8">
      <h1 className="text-2xl font-semibold">LeagueIQ</h1>
      <p className="mt-2 text-neutral-500">
        Your watcher streams games into the database. Coach and review here.
      </p>
      <div className="mt-8 flex flex-col gap-3">
        <Link
          href="/coach"
          className="rounded-lg border p-4 hover:bg-neutral-950"
        >
          <span className="font-medium">Coach</span>
          <span className="block text-sm text-neutral-500">
            Chat with an agent that reads your matches, drill, and reviews.
          </span>
        </Link>
        <Link
          href="/patterns"
          className="rounded-lg border p-4 hover:bg-neutral-950"
        >
          <span className="font-medium">Patterns</span>
          <span className="block text-sm text-neutral-500">
            Rules that keep firing across your recent games.
          </span>
        </Link>
        <Link
          href="/data"
          className="rounded-lg border p-4 hover:bg-neutral-950"
        >
          <span className="font-medium">Stored data</span>
          <span className="block text-sm text-neutral-500">
            Every table, newest first, read-only.
          </span>
        </Link>
      </div>
    </main>
  );
}
