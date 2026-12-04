export default function Loading() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <progress
        aria-label="Loading the page"
        className="h-1 w-40 accent-primary"
      />
      <div
        aria-hidden="true"
        className="mt-4 grid gap-4 motion-safe:animate-pulse lg:grid-cols-3"
      >
        <div className="h-96 rounded-xl border bg-card lg:col-span-2" />
        <div className="h-96 rounded-xl border bg-card" />
        <div className="h-48 rounded-xl border bg-card lg:col-span-2" />
        <div className="h-48 rounded-xl border bg-card" />
      </div>
      <div
        aria-hidden="true"
        className="mt-8 grid gap-2 motion-safe:animate-pulse"
      >
        <div className="h-7 w-40 rounded-md bg-muted" />
        <div className="h-16 rounded-xl border bg-card" />
        <div className="h-16 rounded-xl border bg-card" />
        <div className="h-16 rounded-xl border bg-card" />
      </div>
    </div>
  );
}
