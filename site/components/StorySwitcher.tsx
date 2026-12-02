import Link from "next/link";

import { replays } from "@/lib/data";
import { cn } from "@/lib/utils";

/** Moves between the replayed stories (D-081); the first one is the home page. */
export function StorySwitcher({ current }: { current: string }) {
  return (
    <nav aria-label="Stories" className="border-b border-border">
      <ul className="page-width flex gap-x-6 overflow-x-auto">
        {replays.map((r, i) => (
          <li key={r.slug} className="shrink-0">
            <Link
              href={i === 0 ? "/" : `/replay/${r.slug}`}
              aria-current={r.slug === current ? "page" : undefined}
              className={cn(
                "block border-b-2 py-3 text-sm",
                r.slug === current
                  ? "border-primary text-foreground"
                  : "border-transparent text-muted-foreground hover:text-foreground",
              )}
            >
              {r.name}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
