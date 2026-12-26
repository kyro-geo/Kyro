"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useEffect } from "react";

const WAIT_MS = 3000;

/** After a click that opens something lower on the page (a draft, the editor, a template), brings
 * it into view. The new part can arrive after the address changed, so this waits for it a moment
 * and stops as soon as the reader scrolls. */
export function ShowTarget() {
  const path = usePathname();
  const query = useSearchParams();
  useEffect(() => {
    const id = decodeURIComponent(location.hash.slice(1));
    if (!id) return;
    const off = new AbortController();
    const until = Date.now() + WAIT_MS;
    const look = () => {
      if (off.signal.aborted) return;
      const target = document.getElementById(id);
      if (target) target.scrollIntoView({ block: "start" });
      else if (Date.now() < until) setTimeout(look, 50);
    };
    addEventListener("wheel", () => off.abort(), { signal: off.signal, passive: true });
    addEventListener("touchmove", () => off.abort(), { signal: off.signal, passive: true });
    const frame = requestAnimationFrame(look);
    return () => {
      cancelAnimationFrame(frame);
      off.abort();
    };
  }, [path, query]);
  return null;
}
