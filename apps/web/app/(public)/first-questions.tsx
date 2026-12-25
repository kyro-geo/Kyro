"use client";

import { type ReactNode, useState } from "react";

import styles from "./landing.module.css";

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

/** A visitor picks a trade and a city, and sees the questions. Nothing is asked or measured here. */
export function FirstQuestions({ children }: { children: ReactNode }) {
  const [trade, setTrade] = useState("dentists");
  const [city, setCity] = useState("Lahore");
  return (
    <div className={styles.ask}>
      <div className={styles.askChoose}>
        <Choice legend="Customers look for" options={TRADES} value={trade} onChange={setTrade} />
        <Choice legend="In" options={CITIES} value={city} onChange={setCity} />
        {children}
      </div>
      <ol className={styles.askList} key={`${trade}-${city}`} aria-label="First questions">
        {TEMPLATES.map((template) => (
          <li key={template}>
            {template.replace("{what}", trade).replace("{place}", ` in ${city}`)}
          </li>
        ))}
      </ol>
    </div>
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
