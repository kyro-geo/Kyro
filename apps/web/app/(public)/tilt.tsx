"use client";

import { type ReactNode, useEffect, useRef } from "react";

/** Turns a stage a few degrees towards the pointer. CSS reads --px and --py (landing.module.css). */
export function Tilt({ className, children }: { className?: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const stage = ref.current!;
    const calm = matchMedia("(prefers-reduced-motion: reduce)");
    const move = (e: PointerEvent) => {
      if (e.pointerType === "touch" || calm.matches) return;
      stage.style.setProperty("--px", (e.clientX / innerWidth - 0.5).toFixed(3));
      stage.style.setProperty("--py", (e.clientY / innerHeight - 0.5).toFixed(3));
    };
    addEventListener("pointermove", move, { passive: true });
    return () => removeEventListener("pointermove", move);
  }, []);
  return (
    <div ref={ref} className={className} aria-hidden="true">
      <div>{children}</div>
    </div>
  );
}
