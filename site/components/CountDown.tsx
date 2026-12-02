"use client";

// Animation 1 (D-078): the hero number counts from zero to the change on load.
// Explanation: the size of the move is the story. Motion, 900 ms, strong ease-out.
import { animate } from "motion";
import { useEffect, useRef } from "react";

import { pct, times } from "@/lib/format";
import { EASE_OUT, motionAllowed } from "@/lib/motion";

// `unit` is how the number is written: a percentage, or "n times" for a very large rise.
export function CountDown({
  value,
  unit = "pct",
  className,
}: {
  value: number;
  unit?: "pct" | "times";
  className?: string;
}) {
  const write = unit === "times" ? times : pct;
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (!motionAllowed()) {
      el.removeAttribute("data-pending");
      return;
    }
    el.textContent = write(0);
    el.removeAttribute("data-pending");
    const controls = animate(0, value, {
      duration: 0.9,
      ease: EASE_OUT,
      onUpdate: (v) => {
        el.textContent = write(v);
      },
    });
    return () => {
      controls.stop();
      el.textContent = write(value);
    };
  }, [value, write]);
  return (
    <>
      <span className="sr-only">{write(value)}</span>
      <span ref={ref} aria-hidden data-pending="" className={className}>
        {write(value)}
      </span>
    </>
  );
}
