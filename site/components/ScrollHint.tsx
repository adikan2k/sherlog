"use client";

import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";

/** Goes right after a table: says it scrolls sideways, only while it does (D-095). */
export function ScrollHint() {
  const ref = useRef<HTMLParagraphElement>(null);
  // null until measured: then the line shows on a phone-width screen, as it always did.
  const [scrolls, setScrolls] = useState<boolean | null>(null);
  useEffect(() => {
    const box = ref.current?.previousElementSibling;
    if (!box) return;
    const watch = new ResizeObserver(() => setScrolls(box.scrollWidth > box.clientWidth + 1));
    watch.observe(box);
    return () => watch.disconnect();
  }, []);
  return (
    <p
      ref={ref}
      hidden={scrolls === false}
      className={cn("mt-2 font-mono text-xs text-dim", scrolls === null && "sm:hidden")}
    >
      Scroll sideways for every column
    </p>
  );
}
