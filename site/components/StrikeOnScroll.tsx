"use client";

// Animation 4 (D-078): as the suspects scroll up the screen, a line strikes through each
// wrong theory, and the surviving one turns amber last. Explanation: elimination, shown.
// anime.js, synced to scroll (linear: the reader's scroll is the clock). The strike is a
// background that grows across the title, so it follows a title that wraps.
import { animate, onScroll } from "animejs";
import { useEffect, useRef } from "react";

import { motionAllowed } from "@/lib/motion";

export function StrikeOnScroll({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const root = ref.current;
    if (!root) return;
    const strikes = Array.from(root.querySelectorAll<HTMLElement>("[data-strike]"));
    const accents = Array.from(root.querySelectorAll<HTMLElement>("[data-accent]"));
    if (!motionAllowed()) return;
    const css = getComputedStyle(document.documentElement);
    const muted = css.getPropertyValue("--muted-foreground").trim();
    const amber = css.getPropertyValue("--primary").trim();
    const runs = [
      ...strikes.map((el) =>
        animate(el, {
          backgroundSize: ["0% 2px", "100% 2px"],
          ease: "linear",
          autoplay: onScroll({ target: el, enter: "bottom-=15% top", leave: "center top", sync: true }),
        }),
      ),
      ...accents.map((el) =>
        animate(el, {
          color: [muted, amber],
          ease: "linear",
          autoplay: onScroll({ target: el, enter: "bottom-=15% top", leave: "center top", sync: true }),
        }),
      ),
    ];
    return () => runs.forEach((a) => a.revert());
  }, []);
  return <div ref={ref}>{children}</div>;
}
