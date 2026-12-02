"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "cn";
import { currentState } from "@/lib/nav";

const pages = [
  { href: "/", label: "Overview" },
  { href: "/matches", label: "Matches" },
  { href: "/drills", label: "Drills" },
  { href: "/patterns", label: "Patterns" },
  { href: "/coach", label: "Coach" },
  { href: "/data", label: "Data" },
];

export function Nav() {
  const pathname = usePathname();

  return (
    <header className="border-b bg-background">
      <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-8 px-4 py-1 sm:px-6 lg:px-8">
        <Link
          href="/"
          className="flex min-h-11 items-center rounded-md text-lg font-semibold font-stretch-condensed focus-visible:-outline-offset-2"
        >
          LeagueIQ
        </Link>
        <nav aria-label="Primary">
          <ul className="flex flex-wrap">
            {pages.map((page) => {
              const state = currentState(pathname, page.href);
              return (
                <li key={page.href}>
                  <Link
                    href={page.href}
                    aria-current={state}
                    className={cn(
                      "relative flex min-h-11 items-center rounded-md px-1.5 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors hover:text-foreground focus-visible:-outline-offset-2 sm:px-3",
                      state &&
                        "text-foreground after:absolute after:inset-x-1.5 after:bottom-1.5 after:border-b-2 after:border-primary sm:after:inset-x-3",
                    )}
                  >
                    {page.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
    </header>
  );
}
