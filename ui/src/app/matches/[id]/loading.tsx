export default function MatchLoading() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <progress
        aria-label="Loading the match"
        className="h-1 w-40 accent-primary"
      />
      <div aria-hidden="true" className="motion-safe:animate-pulse">
        <div className="mt-4 h-5 w-48 rounded-md bg-muted" />
        <div className="mt-4 flex items-end justify-between gap-6">
          <div className="h-12 w-64 rounded-md bg-muted" />
          <div className="h-12 w-40 rounded-md bg-muted" />
        </div>
        <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="grid gap-2">
            <div className="h-7 w-52 rounded-md bg-muted" />
            <div className="h-80 rounded-xl border bg-card" />
          </div>
          <div className="grid gap-4">
            <div className="h-56 rounded-xl border bg-card" />
            <div className="h-48 rounded-xl border bg-card" />
          </div>
        </div>
        <div className="mt-8 h-80 rounded-xl border bg-card" />
      </div>
    </div>
  );
}
