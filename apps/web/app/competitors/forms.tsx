"use client";

import Link from "next/link";
import { type ReactNode, useActionState, useState } from "react";

import {
  type ActionState,
  addCompetitor,
  coverPage,
  optimizeGap,
  optimizeKeyword,
  refreshSection,
  rejectSuggestion,
  removeCompetitor,
  setTaskStatus,
} from "./actions";
import styles from "./competitors.module.css";

type Act = (state: ActionState, form: FormData) => Promise<ActionState>;

function Said({ state }: { state: ActionState }) {
  return (
    <>
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
      {state.upgrade && (
        <Link className="button primary" href="/settings?tab=billing">
          See plans
        </Link>
      )}
      {state.done && (
        <p className="note info" role="status">
          {state.done}
        </p>
      )}
    </>
  );
}

/** One button that sends hidden fields. */
function Action(props: {
  act: Act;
  fields: Record<string, string>;
  label: string;
  children?: ReactNode;
  className?: string;
}) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(props.act, {});
  return (
    <form action={submit} className="row">
      {Object.entries(props.fields).map(([name, value]) => (
        <input key={name} type="hidden" name={name} value={value} />
      ))}
      <button className={props.className ?? "button"} disabled={pending} aria-label={props.label}>
        {props.children ?? props.label}
      </button>
      <Said state={state} />
    </form>
  );
}

export function AddCompetitor({
  brand,
  name,
  full = false,
  count,
}: {
  brand: string;
  name?: string;
  full?: boolean;
  /** How many of the plan's competitors are used, beside the button. */
  count?: string;
}) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(addCompetitor, {});
  const id = name ? `site-${name.replace(/\W+/g, "-")}` : "new";
  return (
    <form action={submit} className={`row ${styles.add}`}>
      <input type="hidden" name="brand" value={brand} />
      {name ? (
        <>
          <input type="hidden" name="name" value={name} />
          <input type="hidden" name="source" value="suggested" />
        </>
      ) : (
        <>
          <label htmlFor={`${id}-name`} className="hidden-text">
            Competitor name
          </label>
          <input
            id={`${id}-name`}
            name="name"
            placeholder="Competitor name"
            required
            minLength={2}
          />
        </>
      )}
      <label htmlFor={`${id}-url`} className="hidden-text">
        {name ? `Website of ${name}` : "Competitor website"}
      </label>
      <input id={`${id}-url`} name="url" placeholder="Their website, e.g. rival.com" required />
      <button className="button" disabled={pending || full}>
        {name ? `Accept ${name}` : "Add"}
      </button>
      {count && <span className="muted">{count}</span>}
      {full && !state.error && (
        <p className="note info" role="status">
          You have reached your plan&apos;s competitor limit.{" "}
          <Link href="/settings?tab=billing">See plans</Link> to track more.
        </p>
      )}
      <Said state={state} />
    </form>
  );
}

export function RemoveCompetitor(props: { brand: string; id: string; name: string }) {
  return (
    <Action
      act={removeCompetitor}
      fields={{ brand: props.brand, competitor: props.id }}
      label={`Remove ${props.name}`}
      className="link"
    >
      Remove
    </Action>
  );
}

export function RejectSuggestion({ brand, name }: { brand: string; name: string }) {
  return (
    <Action
      act={rejectSuggestion}
      fields={{ brand, name }}
      label={`Reject ${name}`}
      className="link"
    >
      Reject
    </Action>
  );
}

export function RefreshButton(props: { brand: string; section: string; idempotencyKey: string }) {
  return (
    <Action
      act={refreshSection}
      fields={{ brand: props.brand, section: props.section, key: props.idempotencyKey }}
      label={`Refresh ${props.section.replace("_", " ")}`}
      className="link"
    >
      ↻ Refresh
    </Action>
  );
}

export function OptimizeButton(props: { brand: string; gap: string; topic: string }) {
  return (
    <Action
      act={optimizeGap}
      fields={{ brand: props.brand, gap: props.gap }}
      label={`Optimize: ${props.topic}`}
    >
      Optimize
    </Action>
  );
}

export function CoverPage(props: { brand: string; url: string; topic: string }) {
  return (
    <Action
      act={coverPage}
      fields={{ brand: props.brand, url: props.url }}
      label={`Cover this topic: ${props.topic}`}
    >
      Cover this topic
    </Action>
  );
}

export function OptimizeKeyword(props: { brand: string; kind: string; keyword: string }) {
  return (
    <Action
      act={optimizeKeyword}
      fields={{ brand: props.brand, kind: props.kind, keyword: props.keyword }}
      label={`Optimize: ${props.keyword}`}
    >
      Optimize
    </Action>
  );
}

export function MarkDone(props: { brand: string; task: string; topic: string; done: boolean }) {
  return (
    <Action
      act={setTaskStatus}
      fields={{ brand: props.brand, task: props.task, status: props.done ? "in_progress" : "done" }}
      label={props.done ? `Reopen: ${props.topic}` : `Mark done: ${props.topic}`}
      className="link"
    >
      {props.done ? "Reopen" : "Mark done"}
    </Action>
  );
}

/** FR-3.2: Chart or Table, both from the same stored values. */
export function TrendToggle({
  title,
  chart,
  table,
}: {
  title: ReactNode;
  chart: ReactNode;
  table: ReactNode;
}) {
  const [view, setView] = useState<"chart" | "table">("chart");
  return (
    <div>
      <div className="row">
        {title}
        <div className="segmented push" role="group" aria-label="Trend view">
          {(["chart", "table"] as const).map((v) => (
            <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}>
              {v === "chart" ? "Chart" : "Table"}
            </button>
          ))}
        </div>
      </div>
      {view === "chart" ? chart : table}
    </div>
  );
}

/** FR-3.9: Collapse All and Expand All for the page's sections. */
export function CollapseAll() {
  const all = (open: boolean) =>
    document.querySelectorAll<HTMLDetailsElement>("details[data-section]").forEach((d) => {
      d.open = open;
    });
  return (
    <div className="row">
      <button type="button" className="button" onClick={() => all(false)}>
        Collapse All
      </button>
      <button type="button" className="button" onClick={() => all(true)}>
        Expand All
      </button>
    </div>
  );
}
