import type { Metadata } from "next";
import Link from "next/link";

import { Icon } from "@/components/icon";

import styles from "./about.module.css";

export const metadata: Metadata = {
  title: "About us · Kyro",
  description:
    "Kyro measures how often AI assistants name small and medium businesses in Pakistan and " +
    "abroad, shows how sure each number is, and never promises rankings.",
};

const LOOP = [
  ["Measure", "Kyro asks AI assistants the questions your customers ask, every week."],
  ["Understand", "You see who is named, who is named instead of you, and which pages are cited."],
  ["Act", "Kyro drafts better pages from your own facts. You review and publish them."],
  ["Verify", "It compares the pages you changed with similar pages you left alone."],
] as const;

const NEVER = [
  ["Publish for you", "Kyro drafts. You read it, change it and put it on your own site."],
  ["Promise a result", "No promised rankings, traffic or customers. “Unclear” is a normal answer."],
  ["Invent a fact", "A number we cannot trace to your site or a source becomes a gap to fill."],
  [
    "Write fake reviews",
    "Kyro can draft a request to a real customer. It never writes the review.",
  ],
] as const;

/** The page behind "About us". It says only what the product does today. */
export default function AboutPage() {
  return (
    <div className={styles.page}>
      <header className={styles.top}>
        <h1>About us</h1>
        <p>
          Kyro is built as a BSSE Final Year Project for small and medium businesses in Pakistan and
          abroad. It measures what AI assistants say, shows how sure each number is, and never
          promises rankings, traffic or customers.
        </p>
      </header>

      <section className={styles.why} aria-labelledby="why">
        <h2 id="why">Why we built it</h2>
        <div>
          <p>
            People now ask ChatGPT, Gemini, Perplexity and Claude for an accountant, a clinic or a
            school. The answer names a few businesses. If yours is not one of them, nobody tells
            you.
          </p>
          <p>
            Large companies have teams to look into this. A shop, a clinic or a small firm usually
            does not. Kyro gives its owner the same view in plain words, with a clear next step.
          </p>
        </div>
      </section>

      <section aria-labelledby="loop">
        <h2 id="loop">What Kyro does, every week</h2>
        <ol className={styles.loop}>
          {LOOP.map(([name, text]) => (
            <li key={name}>
              <h3>{name}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className={styles.why} aria-labelledby="sure">
        <h2 id="sure">How sure a number is</h2>
        <div>
          <p>
            An AI assistant can answer the same question differently tomorrow. So every score comes
            with a 95% band, the range it probably lies in. Kyro calls a change real only when the
            bands stop overlapping.
          </p>
          <p>
            Kyro asks through the engine makers’ official APIs. The apps on your phone can answer
            differently, and we say so inside the product. The method is in the{" "}
            <Link href="/docs">Documentation</Link>.
          </p>
        </div>
      </section>

      <section aria-labelledby="never">
        <h2 id="never">What Kyro never does</h2>
        <ul className={styles.never}>
          {NEVER.map(([name, text]) => (
            <li key={name}>
              <Icon name="close" size={22} />
              <div>
                <h3>{name}</h3>
                <p>{text}</p>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className={styles.end} aria-labelledby="start">
        <h2 id="start">See what AI says about your business</h2>
        <p>
          The free plan stays free. How each part works is in the{" "}
          <Link href="/docs">Documentation</Link>.
        </p>
        <p>
          <Link href="/signup" className="button primary">
            Start free
          </Link>
        </p>
      </section>
    </div>
  );
}
