"use client";

import { Fragment, type ReactNode, useState } from "react";

import { Icon } from "@/components/icon";
import { COMPARE, compareCell, type Plan } from "@/lib/pricing";

import styles from "./landing.module.css";

type Column = { plan: Plan; featured: boolean; head: ReactNode; action: ReactNode };

/** "Yes" and "No" as signs, with the word for screen readers; anything else as it is. */
export function Mark({ value }: { value: string }) {
  if (value === "No")
    return (
      <>
        <Icon name="gap" size={18} />
        <span className="hidden-text">Not included</span>
      </>
    );
  if (!value.startsWith("Yes")) return value;
  return (
    <>
      <Icon name="results" size={18} />
      {value.slice(5) || <span className="hidden-text">Included</span>}
    </>
  );
}

/** Every plan beside the others, with the main rows; the button shows all of them. */
export function PlanTable({ plans }: { plans: Column[] }) {
  const [all, setAll] = useState(false);
  const tone = (featured: boolean) => (featured ? styles.top : undefined);
  return (
    <div className={styles.wide}>
      <table className={styles.plans} id="plan-table">
        <caption className="hidden-text">
          The plans. All limits come from the plans configuration.
        </caption>
        <thead>
          <tr>
            <td>
              <span className="hidden-text">Feature</span>
            </td>
            {plans.map(({ plan, featured, head, action }) => (
              <th scope="col" key={plan.id} className={tone(featured)} aria-label={plan.name}>
                {head}
                {action}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {COMPARE.map((group) => (
            <Fragment key={group.title}>
              {all && (
                <tr className={styles.group}>
                  <th scope="rowgroup">{group.title}</th>
                  {plans.map(({ plan, featured }) => (
                    <td key={plan.id} className={tone(featured)} />
                  ))}
                </tr>
              )}
              {group.rows
                .filter((row) => all || row.main)
                .map((row) => (
                  <tr key={row.label}>
                    <th scope="row">{row.label}</th>
                    {plans.map(({ plan, featured }) => (
                      <td key={plan.id} className={tone(featured)}>
                        <Mark value={compareCell(row, plan)} />
                      </td>
                    ))}
                  </tr>
                ))}
            </Fragment>
          ))}
        </tbody>
      </table>
      <button
        type="button"
        className={styles.all}
        aria-expanded={all}
        aria-controls="plan-table"
        onClick={() => setAll(!all)}
      >
        {all ? "Show fewer features" : "Compare all plan features"}
      </button>
    </div>
  );
}
