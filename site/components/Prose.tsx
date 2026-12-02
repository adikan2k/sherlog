// Text from docs/FAILURES.md as written: lines that start "- " or "1. " become list items,
// `code`, **bold** and *emphasis* are styled, everything else is shown as plain text.
import { Fragment } from "react";

export function Inline({ text }: { text: string }) {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*)/g);
  return (
    <>
      {parts.map((p, i) => {
        if (p.startsWith("`") && p.endsWith("`"))
          return (
            <code key={i} className="rounded-sm bg-secondary px-1 font-mono text-[0.85em]">
              {p.slice(1, -1)}
            </code>
          );
        if (p.startsWith("**") && p.endsWith("**"))
          return (
            <strong key={i} className="font-semibold text-foreground">
              {p.slice(2, -2)}
            </strong>
          );
        if (p.length > 2 && p.startsWith("*") && p.endsWith("*"))
          return <em key={i}>{p.slice(1, -1)}</em>;
        return <Fragment key={i}>{p}</Fragment>;
      })}
    </>
  );
}

export function Prose({ text }: { text: string }) {
  const lines = text.split("\n");
  const head = lines.filter((l) => !/^(- |\d+\. )/.test(l));
  const items = lines.filter((l) => /^(- |\d+\. )/.test(l));
  return (
    <div className="flex flex-col gap-2">
      {head.map((l, i) => (
        <p key={i}>
          <Inline text={l} />
        </p>
      ))}
      {items.length > 0 && (
        <ul className="flex list-disc flex-col gap-1.5 pl-5 marker:text-dim">
          {items.map((l, i) => (
            <li key={i}>
              <Inline text={l.replace(/^(- |\d+\. )/, "")} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
