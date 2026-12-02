"use client";

// Tells the boot script's failsafe (lib/motion.ts) that the page's scripts are running.
import { useEffect } from "react";

import { markReady } from "@/lib/motion";

export function Ready() {
  useEffect(markReady, []);
  return null;
}
