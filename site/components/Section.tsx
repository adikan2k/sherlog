// A page section in direction D: a mono label, a condensed heading, then the content.
export function Section({
  id,
  label,
  title,
  intro,
  children,
}: {
  id?: string;
  label: string;
  title: string;
  intro?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section id={id} className="page-width scroll-mt-8 py-16">
      <p className="font-mono text-xs tracking-[0.2em] text-dim uppercase">{label}</p>
      <h2 className="mt-3 font-display text-4xl leading-none font-bold [font-stretch:75%] sm:text-5xl xl:text-6xl">
        {title}
      </h2>
      {intro && (
        <div className="mt-5 max-w-3xl text-base leading-relaxed text-muted-foreground">{intro}</div>
      )}
      <div className="mt-10">{children}</div>
    </section>
  );
}

/** The top of a page that is not the replay: a label, a large title and a lead. */
export function PageHeader({
  label,
  title,
  children,
}: {
  label: string;
  title: string;
  children?: React.ReactNode;
}) {
  return (
    <header className="page-width pt-14 pb-6 sm:pt-20">
      <p className="font-mono text-xs tracking-[0.2em] text-dim uppercase">{label}</p>
      <h1 className="mt-4 font-display text-6xl leading-[0.9] font-black [font-stretch:62%] sm:text-8xl">
        {title}
      </h1>
      {children && (
        <div className="mt-8 max-w-3xl text-xl leading-snug text-balance sm:text-2xl">{children}</div>
      )}
    </header>
  );
}
