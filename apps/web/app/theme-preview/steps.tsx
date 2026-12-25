"use client";

import { STEPS } from "@/app/(public)/demo";

/** The four steps of the walk-through, all open at once: for the pages that show them in full. */
export function Steps({ className }: { className: string }) {
  return (
    <ol className={className}>
      {STEPS.map((step) => (
        <li key={step.tab}>
          <div>
            <h3>{step.title}</h3>
            <p>{step.text}</p>
            <ul>
              {step.points.map((point) => (
                <li key={point}>{point}</li>
              ))}
            </ul>
          </div>
          <div className="tp-sample">
            <span className="tag">Sample: no real data</span>
            {step.sample}
          </div>
        </li>
      ))}
    </ol>
  );
}
