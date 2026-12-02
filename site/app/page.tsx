// A placeholder until the replay page (Task 3). It shows the type, colours and a shadcn
// button in direction D, and carries no figures: every number on this site comes from
// site/data, written by scripts/export_site_data.py.
import { Button } from "@/components/ui/button";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center gap-8 px-6 py-24">
      <p className="font-mono text-xs tracking-widest text-dim uppercase">
        On-call business analyst agent
      </p>
      <h1 className="font-display text-6xl leading-none font-extrabold tracking-tight [font-stretch:75%] sm:text-8xl">
        Sherlog
      </h1>
      <p className="max-w-xl text-lg text-muted-foreground">
        When a business number moves, Sherlog works out whether the number is wrong or the
        business changed, tests the cause with read-only SQL, and names the{" "}
        <span className="text-primary">team that owns it</span>.
      </p>
      <div>
        <Button>The replay is coming</Button>
      </div>
    </main>
  );
}
