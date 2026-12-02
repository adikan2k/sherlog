"use client";

// Animation 1 (D-078): the hero number counts from zero to the change on load.
// Explanation: the size of the move is the story. Motion, 900 ms, strong ease-out.
import { animate } from "motion";
import { useEffect, useRef } from "react";

import { pct } from "@/lib/format";
import { EASE_OUT, motionAllowed } from "@/lib/motion";

export function CountDown({ value, className }: { value: number; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (!motionAllowed()) {
      el.removeAttribute("data-pending");
      return;
    }
    el.textContent = pct(0);
    el.removeAttribute("data-pending");
    const controls = animate(0, value, {
      duration: 0.9,
      ease: EASE_OUT,
      onUpdate: (v) => {
        el.textContent = pct(v);
      },
    });
    return () => {
      controls.stop();
      el.textContent = pct(value);
    };
  }, [value]);
  return (
    <>
      <span className="sr-only">{pct(value)}</span>
      <span ref={ref} aria-hidden data-pending="" className={className}>
        {pct(value)}
      </span>
    </>
  );
}
