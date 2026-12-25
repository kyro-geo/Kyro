"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import styles from "./compare.module.css";

type Choice = { screen: string; mode: string; size: string };

const SIDES = [
  { layout: "original", name: "Your layout", note: "The current Kyro pages in Vitrine" },
  { layout: "own", name: "Vitrine layout", note: "The pages arranged for Vitrine" },
];
const CHOICES = {
  screen: { home: "Landing", dashboard: "Dashboard" },
  mode: { light: "Light", dark: "Dark" },
  size: { desktop: "Desktop", phone: "Phone" },
};

/** Both pages at a real screen width, made smaller to fit. Scrolling one scrolls the other. */
export function Compare(choice: Choice) {
  const box = useRef<HTMLDivElement>(null);
  const lead = useRef(0);
  const frames = useRef<(HTMLIFrameElement | null)[]>([]);
  const [fit, setFit] = useState({ scale: 0.5, height: 1200 });
  const width = choice.size === "phone" ? 390 : 1440;

  useEffect(() => {
    const pane = box.current!;
    const size = new ResizeObserver(() => {
      const scale = Math.min(1, pane.clientWidth / width);
      setFit({ scale, height: pane.clientHeight / scale });
    });
    size.observe(pane);
    return () => size.disconnect();
  }, [width]);

  // The pages have different lengths, so the same share of each is shown.
  const link = (from: number) => {
    const here = frames.current[from]?.contentWindow;
    here?.addEventListener(
      "scroll",
      () => {
        const there = frames.current[1 - from]?.contentWindow;
        // Only the pane under the pointer or with the focus leads; the other follows.
        if (!there || lead.current !== from) return;
        const long = (w: Window) => w.document.documentElement.scrollHeight - w.innerHeight;
        there.scrollTo({ top: (here.scrollY / long(here)) * long(there), behavior: "instant" });
      },
      { passive: true },
    );
    for (const event of ["wheel", "pointerdown", "touchstart", "keydown"])
      here?.addEventListener(event, () => (lead.current = from), { passive: true });
  };

  const to = (change: Partial<Choice>) =>
    `/theme-preview/compare?${new URLSearchParams({ ...choice, ...change })}`;
  return (
    <main className={styles.page}>
      <nav className={styles.bar} aria-label="Comparison">
        <Link href="/theme-preview?theme=vitrine">All themes</Link>
        {Object.entries(CHOICES).map(([key, options]) => (
          <div key={key}>
            {Object.entries(options).map(([value, name]) => (
              <Link
                key={value}
                href={to({ [key]: value })}
                aria-current={choice[key as keyof Choice] === value || undefined}
              >
                {name}
              </Link>
            ))}
          </div>
        ))}
      </nav>
      <div className={styles.sides} data-size={choice.size}>
        {SIDES.map(({ layout, name, note }, i) => {
          const url = `/theme-preview?theme=vitrine&layout=${layout}&screen=${choice.screen}&mode=${choice.mode}`;
          return (
            <section key={layout} aria-label={name}>
              <h1>
                {name} <small>{note}</small>
                <Link href={url}>Open full size</Link>
              </h1>
              <div ref={i === 0 ? box : undefined} className={styles.pane}>
                <iframe
                  key={url + choice.size}
                  ref={(frame) => {
                    frames.current[i] = frame;
                  }}
                  title={name}
                  src={`${url}&bare=1`}
                  onLoad={() => link(i)}
                  style={{ width, height: fit.height, transform: `scale(${fit.scale})` }}
                />
              </div>
            </section>
          );
        })}
      </div>
    </main>
  );
}
