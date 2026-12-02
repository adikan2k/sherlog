// Shared by the four animations (D-078).

/** The strong ease-out from the emilkowalski animation skills: entrances and reveals. */
export const EASE_OUT = [0.23, 1, 0.32, 1] as const;

/** False when the reader asked for reduced motion (the OS setting, or `?reduced` in the
 * address, which the layout's inline script turns into the `reduce-motion` class). */
export function motionAllowed(): boolean {
  if (typeof window === "undefined") return false;
  if (document.documentElement.classList.contains("reduce-motion")) return false;
  return !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** Runs before first paint: marks that JavaScript runs, and honours `?reduced`. If the page's
 * own scripts have not started within 3 s (a failed download, a blocker, an old browser), it
 * removes the mark, so every element shows in its final state instead of staying hidden. */
export const BOOT_SCRIPT =
  "document.documentElement.classList.add('js');" +
  "if(/[?&]reduced\\b/.test(location.search))document.documentElement.classList.add('reduce-motion');" +
  "setTimeout(function(){if(!window.__sherlogReady)document.documentElement.classList.remove('js')},3000);";

/** Called once React has mounted: the boot script's failsafe then leaves the page alone. */
export function markReady(): void {
  (window as unknown as { __sherlogReady?: boolean }).__sherlogReady = true;
}

/** Calls `start` once, the first time `el` is at least `amount` in view. Returns a cleanup. */
export function onceInView(el: Element, start: () => void, amount = 0.15): () => void {
  const io = new IntersectionObserver(
    (entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        io.disconnect();
        start();
      }
    },
    { threshold: amount },
  );
  io.observe(el);
  return () => io.disconnect();
}
