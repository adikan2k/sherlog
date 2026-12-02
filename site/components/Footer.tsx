import { REPO_URL, replay } from "@/lib/data";

export function Footer() {
  return (
    <footer className="mt-24 border-t border-border">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 px-6 py-10 text-xs leading-relaxed text-dim">
        <p>
          Data:{" "}
          {replay.credits.map((c, i) => (
            <span key={c.name}>
              {i > 0 && "; "}
              {c.name}, licensed {c.licence}
            </span>
          ))}
          . Raw files are not in the repository.
        </p>
        <p>
          The change log, pipeline log, owners file and dashboard views are simulated for this
          project. They are not Olist&apos;s.
        </p>
        <p>
          <a href={REPO_URL} className="text-muted-foreground hover:text-foreground">
            Source on GitHub
          </a>
        </p>
      </div>
    </footer>
  );
}
