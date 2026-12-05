import Link from "next/link";

import { REPO_URL } from "@/lib/data";

const LINKS = [
  { href: "/", label: "Replay" },
  { href: "/airline", label: "Historical airline replay" },
  { href: "/scoreboard", label: "Scoreboard" },
  { href: "/failures", label: "What it gets wrong" },
  { href: "/architecture", label: "How it works" },
];

export function Nav() {
  return (
    <header className="border-b border-border">
      <nav className="page-width flex flex-wrap items-center justify-between gap-x-8 gap-y-3 py-4">
        <Link href="/" className="font-mono text-sm font-semibold tracking-[0.2em] uppercase">
          Sherlog
        </Link>
        <ul className="flex flex-wrap gap-x-5 gap-y-2 font-mono text-xs text-muted-foreground">
          {LINKS.map((l) => (
            <li key={l.href}>
              <Link href={l.href} className="transition-colors hover:text-foreground">
                {l.label}
              </Link>
            </li>
          ))}
          <li>
            <a href={REPO_URL} className="transition-colors hover:text-foreground">
              GitHub
            </a>
          </li>
        </ul>
      </nav>
    </header>
  );
}
