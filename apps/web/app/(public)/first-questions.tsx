"use client";

import { useEffect, useRef, useState } from "react";

import { Icon } from "@/components/icon";

import styles from "./landing.module.css";
import { SAMPLE } from "./sample";

/** The first five of `_TEMPLATES` in apps/api/kyro_api/measure/questions.py: what a new brand is
 * really asked about. tests/first-questions.test.tsx keeps the two the same. */
export const TEMPLATES = [
  "What are the best {what}{place}?",
  "Can you recommend {what}{place}?",
  "Which {what}{place} have good reviews?",
  "Which {what}{place} are the most trusted?",
  "Which {what}{place} are good and affordable?",
];

const TRADES = [
  "dentists",
  "accountants",
  "private schools",
  "marketing agencies",
  "clothing shops",
];
const CITIES = ["Lahore", "Karachi", "Islamabad", "Dubai"];

/**
 * A visitor picks a trade and a city and sees the questions. Pointing at a question, or pressing it,
 * builds its row of sample results; the board empties again when the pointer and the focus leave it.
 * Nothing is asked or measured here.
 */
export function FirstQuestions() {
  const [trade, setTrade] = useState("dentists");
  const [city, setCity] = useState("Lahore");
  const [asked, setAsked] = useState<number[]>([]);
  const board = useRef<HTMLTableSectionElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const build = (row: number) => {
    clearTimeout(timer.current);
    setAsked((rows) => (rows.includes(row) ? rows : [...rows, row]));
  };
  const empty = () => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      const el = board.current;
      if (el && !el.contains(document.activeElement) && !el.matches(":hover")) setAsked([]);
    }, 700);
  };

  // The first row builds itself once, to show what the board does.
  useEffect(() => {
    if (!("IntersectionObserver" in window)) return;
    let first: ReturnType<typeof setTimeout>;
    const sight = new IntersectionObserver(
      ([entry]) => {
        if (!entry?.isIntersecting) return;
        sight.disconnect();
        first = setTimeout(() => setAsked((rows) => (rows.length ? rows : [0])), 350);
      },
      { threshold: 0.6 },
    );
    sight.observe(board.current!);
    return () => {
      sight.disconnect();
      clearTimeout(first);
      clearTimeout(timer.current);
    };
  }, []);

  const choose = (set: (value: string) => void) => (value: string) => {
    set(value);
    setAsked([]);
  };
  return (
    <>
      <div className={styles.pick}>
        <Choice
          legend="What customers look for"
          options={TRADES}
          value={trade}
          onChange={choose(setTrade)}
        />
        <Choice legend="City" options={CITIES} value={city} onChange={choose(setCity)} />
      </div>
      <table className={styles.asks}>
        <thead>
          <tr>
            <th scope="col">First questions</th>
            {SAMPLE.map(({ name }) => (
              <th scope="col" key={name}>
                <span>{name}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody
          ref={board}
          onPointerLeave={(e) => e.pointerType !== "touch" && empty()}
          onBlur={empty}
        >
          {TEMPLATES.map((template, row) => {
            const on = asked.includes(row);
            return (
              <tr
                key={template}
                className={on ? styles.asked : undefined}
                onPointerEnter={(e) => e.pointerType !== "touch" && build(row)}
              >
                <th scope="row">
                  <button
                    type="button"
                    className={styles.ask}
                    onClick={() => build(row)}
                    onFocus={(e) => e.target.matches(":focus-visible") && build(row)}
                  >
                    {template.replace("{what}", trade).replace("{place}", ` in ${city}`)}
                  </button>
                </th>
                {SAMPLE.map(({ name, named }, i) => (
                  <td key={name}>
                    <span
                      className={styles.slot}
                      style={{ "--n": i } as React.CSSProperties}
                      aria-hidden="true"
                    >
                      {named[row] ? (
                        <>
                          <b />
                          <b />
                          <b />
                          <Icon name="results" />
                        </>
                      ) : (
                        <Icon name="gap" />
                      )}
                    </span>
                    <span className="hidden-text">
                      {!on ? "Not asked yet" : named[row] ? "Named, sample" : "Not named, sample"}
                    </span>
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className={styles.aside}>
        Point at a question, or press it, to ask all four. A block means the answer names the
        business. Sample results.
      </p>
    </>
  );
}

function Choice({
  legend,
  options,
  value,
  onChange,
}: {
  legend: string;
  options: string[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <fieldset>
      <legend>{legend}</legend>
      {options.map((option) => (
        <label key={option}>
          <input
            type="radio"
            name={legend}
            checked={option === value}
            onChange={() => onChange(option)}
          />
          <span>{option}</span>
        </label>
      ))}
    </fieldset>
  );
}
