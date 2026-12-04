import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <h1 className="text-2xl font-semibold text-balance">Page not found</h1>
      <p className="mt-2 max-w-prose text-muted-foreground">
        No page lives at this address.
      </p>
      <Link
        href="/"
        className="mt-4 inline-flex min-h-6 items-center text-primary underline-offset-4 hover:underline pointer-coarse:min-h-11"
      >
        Go to the overview
      </Link>
    </div>
  );
}
