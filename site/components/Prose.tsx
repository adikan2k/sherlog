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

const ITEM = /^(- |\d+\. )/;

/** The lines in their written order: a paragraph per line, consecutive list items in one list. */
function blocks(text: string): (string | string[])[] {
  const out: (string | string[])[] = [];
  for (const line of text.split("\n")) {
    if (ITEM.test(line)) {
      const last = out[out.length - 1];
      if (Array.isArray(last)) last.push(line.replace(ITEM, ""));
      else out.push([line.replace(ITEM, "")]);
    } else {
      out.push(line);
    }
  }
  return out;
}

export function Prose({ text }: { text: string }) {
  return (
    <div className="flex flex-col gap-2">
      {blocks(text).map((b, i) =>
        Array.isArray(b) ? (
          <ul key={i} className="flex list-disc flex-col gap-1.5 pl-5 marker:text-dim">
            {b.map((item, j) => (
              <li key={j}>
                <Inline text={item} />
              </li>
            ))}
          </ul>
        ) : (
          <p key={i}>
            <Inline text={b} />
          </p>
        ),
      )}
    </div>
  );
}
