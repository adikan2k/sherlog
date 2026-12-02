"use client";

// Animation 2 (D-078): the graph's line draws itself left to right when the graph comes
// into view, then the alert point appears and pulses once. Explanation: the eye follows
// the weeks to the drop. anime.js line drawing, 1400 ms, then a 700 ms pulse; both ease-out.
import { animate, cubicBezier, svg, utils } from "animejs";
import { useEffect, useRef } from "react";

import { EASE_OUT, motionAllowed, onceInView } from "@/lib/motion";

export function DrawnLine({ points, cx, cy }: { points: string; cx: number; cy: number }) {
  const line = useRef<SVGPolylineElement>(null);
  const dot = useRef<SVGCircleElement>(null);
  const ring = useRef<SVGCircleElement>(null);

  useEffect(() => {
    const els = [line.current, dot.current, ring.current];
    if (els.some((e) => !e)) return;
    const [l, d, r] = els as [SVGPolylineElement, SVGCircleElement, SVGCircleElement];
    if (!motionAllowed()) {
      els.forEach((e) => e!.removeAttribute("data-pending"));
      return;
    }
    const ease = cubicBezier(...EASE_OUT);
    const [drawable] = svg.createDrawable(l);
    utils.set(drawable, { draw: "0 0" });
    l.removeAttribute("data-pending");
    let stopped = false;
    const stop = onceInView(
      l.ownerSVGElement ?? l,
      () => {
        animate(drawable, {
          draw: ["0 0", "0 1"],
          duration: 1400,
          ease,
          onComplete: () => {
            if (stopped) return;
            d.removeAttribute("data-pending");
            animate(d, { opacity: [0, 1], duration: 200, ease });
            r.removeAttribute("data-pending");
            animate(r, { scale: [1, 3], opacity: [0.7, 0], duration: 700, ease });
          },
        });
      },
      0.4,
    );
    return () => {
      stopped = true;
      stop();
    };
  }, []);

  return (
    <>
      <polyline
        ref={line}
        data-pending=""
        points={points}
        fill="none"
        className="stroke-foreground"
        strokeWidth={2}
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      <circle
        ref={ring}
        data-pending=""
        cx={cx}
        cy={cy}
        r={5}
        className="fill-primary opacity-0 [transform-box:fill-box] [transform-origin:center]"
      />
      <circle ref={dot} data-pending="" cx={cx} cy={cy} r={5} className="fill-primary" />
    </>
  );
}
