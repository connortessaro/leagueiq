export default function DeathsLoading() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <progress
        aria-label="Loading the death review"
        className="h-1 w-40 accent-primary"
      />
      <div aria-hidden="true" className="motion-safe:animate-pulse">
        <div className="mt-4 h-5 w-64 rounded-md bg-muted" />
        <div className="mt-4 h-8 w-72 rounded-md bg-muted" />
        <div className="mt-6 grid gap-6 md:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
          <div className="aspect-square rounded-xl border bg-card" />
          <div className="grid content-start gap-4">
            <div className="h-40 rounded-xl border bg-card" />
            <div className="h-36 rounded-xl border bg-card" />
          </div>
        </div>
        <div className="mt-8 h-[min(80dvh,40rem)] rounded-xl border bg-card" />
      </div>
    </div>
  );
}
