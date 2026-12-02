"use client";

// Animation 3 (D-078): the investigation log appears line by line when it comes into view.
// Explanation: the reader sees the order the steps ran in. Motion, each line 250 ms
// (opacity and a 4 px rise), 40 ms apart, strong ease-out.
import { animate, stagger } from "motion";
import { useEffect, useRef } from "react";

import { EASE_OUT, motionAllowed, onceInView } from "@/lib/motion";

export function TypedLog({ children, className }: { children: React.ReactNode; className?: string }) {
  const ref = useRef<HTMLOListElement>(null);
  useEffect(() => {
    const list = ref.current;
    if (!list) return;
    // Every line, not only those still marked: React's development mode runs this effect
    // twice, and the first run has already removed the markers.
    const lines = Array.from(list.children) as HTMLElement[];
    if (lines.length === 0) return;
    if (!motionAllowed()) {
      lines.forEach((li) => li.removeAttribute("data-pending"));
      return;
    }
    lines.forEach((li) => {
      li.style.opacity = "0";
      li.removeAttribute("data-pending");
    });
    return onceInView(list, () => {
      animate(
        lines,
        { opacity: [0, 1], y: [4, 0] },
        { duration: 0.25, delay: stagger(0.04), ease: EASE_OUT },
      );
    });
  }, []);
  return (
    <ol ref={ref} className={className}>
      {children}
    </ol>
  );
}
