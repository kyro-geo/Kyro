"use client";

import { type ReactNode, useState } from "react";

import { Icon } from "@/components/icon";

import styles from "./landing.module.css";

type Step = {
  tab: string;
  title: string;
  text: string;
  points: string[];
  sample: ReactNode;
};

const Line = ({ name, children }: { name: string; children: ReactNode }) => (
  <p className={styles.line}>
    <span>{name}</span>
    <b>{children}</b>
  </p>
);

/** The shape of each result. No score, count or percentage: nothing here was measured (D-082). */
const STEPS: Step[] = [
  {
    tab: "Crawl",
    title: "Crawl your site",
    text: "Kyro reads your public pages and works out what you do, where and for whom. You confirm it.",
    points: [
      "Follows robots.txt and your sitemap",
      "Finds the structured data you already have",
      "Runs its readiness checks with no AI calls",
    ],
    sample: (
      <>
        <Line name="Title">Found</Line>
        <Line name="Meta description">Missing</Line>
        <Line name="Headings">Found</Line>
        <Line name="JSON-LD schema">Missing on some pages</Line>
        <Line name="robots.txt">AI engines may read this site</Line>
      </>
    ),
  },
  {
    tab: "Score",
    title: "Score your visibility",
    text: "Kyro asks the engines the questions your buyers ask, then reads the answers for your business.",
    points: [
      "One score per engine, with its 95% confidence band",
      "Many answers, not one lucky one",
      "See who appears instead of you",
    ],
    sample: (
      <>
        <p className={styles.reply}>
          People often recommend Business A and <mark>your business</mark>. Business B is also
          named.
        </p>
        <Line name="Your score">With its 95% band</Line>
        <div className={styles.band} aria-hidden="true">
          <i />
          <b />
        </div>
        <Line name="Named instead">Each business the answers mention</Line>
        <Line name="Sources">The pages the engine cited</Line>
      </>
    ),
  },
  {
    tab: "Rewrite",
    title: "Rewrite what’s weak",
    text: "Kyro drafts better pages for the questions you lost, using only facts from you or your site.",
    points: [
      "The fact guard blocks invented numbers",
      "You copy it, download it, or open a pull request",
      "Kyro never publishes for you",
    ],
    sample: (
      <>
        <p className={styles.when}>Before</p>
        <p className={styles.before}>We offer flexible pricing and great support.</p>
        <p className={styles.when}>After, checked by the fact guard</p>
        <p className={styles.after}>
          Plans start at <mark>[ADD VERIFIED PRICE]</mark> a month and include email support.
        </p>
      </>
    ),
  },
  {
    tab: "Track",
    title: "Track what changed",
    text: "Kyro measures again every week and compares the pages you changed with pages you left alone.",
    points: [
      "Observed after you published, never “caused”",
      "“No visible change yet” when nothing moved",
      "No promised traffic gains",
    ],
    sample: (
      <>
        <p>Every fix has a status:</p>
        <p className="row">
          <span className="tag warning">Open</span>
          <span className="tag">In progress</span>
          <span className="tag success">Done</span>
          <span className="tag success">Verified</span>
        </p>
        <p>Every measured change has a verdict:</p>
        <p className="row">
          <span className="tag success">Helped</span>
          <span className="tag">Unclear</span>
          <span className="tag warning">Too early</span>
        </p>
      </>
    ),
  },
];

/** The four steps on one board, which turns like a tile (S-1, FR-9.1). It moves on by itself until
 * it is paused or a step is chosen. */
export function Demo() {
  const [at, setAt] = useState(0);
  const [was, setWas] = useState(-1);
  const [playing, setPlaying] = useState(true);
  const go = (next: number) => {
    if (next === at) return;
    setWas(at);
    setAt(next);
  };
  return (
    <div>
      <ol className={styles.tabs}>
        {STEPS.map((step, i) => (
          <li key={step.tab}>
            <button
              type="button"
              aria-label={`Step ${i + 1}: ${step.title}`}
              aria-current={i === at ? "step" : undefined}
              onClick={() => {
                go(i);
                setPlaying(false);
              }}
            >
              {i === at && (
                <i
                  aria-hidden="true"
                  style={{ animationPlayState: playing ? "running" : "paused" }}
                  onAnimationEnd={() => go((at + 1) % STEPS.length)}
                />
              )}
              {step.title}
            </button>
          </li>
        ))}
      </ol>
      <div className={styles.show}>
        <div className={styles.flip}>
          {STEPS.map((step, i) => (
            <div
              key={step.tab}
              className={`${styles.face} ${i === at ? styles.on : i === was ? styles.was : ""}`}
              aria-hidden={i !== at}
            >
              <span className={styles.label}>Sample: no real data</span>
              {step.sample}
            </div>
          ))}
        </div>
        <div className={styles.told}>
          {STEPS.map((step, i) => (
            <article
              key={step.tab}
              className={i === at ? styles.on : undefined}
              aria-hidden={i !== at}
            >
              <h3>{step.title}</h3>
              <p>{step.text}</p>
              <ul>
                {step.points.map((point) => (
                  <li key={point}>
                    <Icon name="results" size={18} />
                    {point}
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      </div>
      <button type="button" className={styles.play} onClick={() => setPlaying(!playing)}>
        {playing ? "Pause demo" : "Play demo"}
      </button>
    </div>
  );
}
