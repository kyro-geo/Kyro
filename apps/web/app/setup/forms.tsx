"use client";

import Link from "next/link";
import { startTransition, useActionState, useState, type ReactNode } from "react";

import { HumanCheck } from "@/components/human-check";
import type { Brand, QuestionList } from "@/lib/api";
import type { Country } from "@/lib/words";

import { addWebsite, saveProfile, saveQuestions, scanAgain, type FormState } from "./actions";
import styles from "./setup.module.css";

type Action = (state: FormState, form: FormData) => Promise<FormState>;

/** A form with Back on the left and the next step on the right. */
function Step({
  action,
  brand,
  back,
  next,
  siteKey,
  closed = false,
  children,
}: {
  action: Action;
  brand?: string;
  back?: string;
  next: string;
  /** Asks Cloudflare for the human check, which a free scan needs (D-113). */
  siteKey?: string | null;
  /** This server cannot do the check, so it takes no free scans. */
  closed?: boolean;
  children?: ReactNode;
}) {
  const [state, submit, pending] = useActionState<FormState, FormData>(action, {});
  const [human, setHuman] = useState(false);
  return (
    <form
      onSubmit={(event) => {
        // Not `action`: React would empty the fields when the server refuses them.
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        startTransition(() => submit(form));
      }}
    >
      {brand && <input type="hidden" name="brand" value={brand} />}
      {children}
      {siteKey && <HumanCheck siteKey={siteKey} attempt={state} onReady={setHuman} />}
      {closed && (
        <p className="note" role="status">
          New free scans are not open right now. Try again later.
        </p>
      )}
      {state.error && (
        <p className="note error" role="alert">
          {state.error} {state.upgrade && <Link href="/settings?tab=billing">See the plans</Link>}
        </p>
      )}
      <div className={`row ${styles.actions}`}>
        {back && (
          <Link className="button" href={back}>
            ← Back
          </Link>
        )}
        <button
          type="submit"
          className="primary push"
          disabled={pending || closed || (!!siteKey && !human)}
        >
          {pending ? "One moment…" : next}
        </button>
      </div>
    </form>
  );
}

/** `typed` is the address from the landing page (FR-9.3): it pre-fills the box, nothing more. */
export function WebsiteForm({
  domain,
  typed,
  replaces,
  back,
  siteKey,
  closed,
  askTerms = false,
}: {
  domain?: string;
  typed?: string;
  /** The brand in setup that a new address replaces ("Back"). None when adding a brand. */
  replaces?: string;
  back?: string;
  siteKey?: string | null;
  closed?: boolean;
  /** An account from Google or GitHub never saw the sign-up form, so it accepts the terms here. */
  askTerms?: boolean;
}) {
  return (
    <Step
      action={addWebsite}
      back={back ?? (domain ? "/setup" : "/")}
      next="Analyze"
      siteKey={siteKey}
      closed={closed}
    >
      {replaces && <input type="hidden" name="replaces" value={replaces} />}
      <label htmlFor="url">Website</label>
      <input
        id="url"
        name="url"
        defaultValue={domain ?? typed}
        placeholder="yourbusiness.com"
        autoComplete="url"
        autoCapitalize="none"
        spellCheck={false}
        maxLength={2048}
        required
      />
      {askTerms && (
        <label className={styles.agree}>
          <input type="checkbox" name="terms" required />
          <span>
            I agree to the{" "}
            <a href="/terms" target="_blank">
              Terms
            </a>{" "}
            and the{" "}
            <a href="/privacy" target="_blank">
              Privacy Policy
            </a>
          </span>
        </label>
      )}
    </Step>
  );
}

export function ScanAgainForm({ brand }: { brand: string }) {
  return <Step action={scanAgain} brand={brand} next="Scan again" />;
}

/** `countries` comes from the server: Node and the browser name some countries differently. */
export function ProfileForm({ brand, countries }: { brand: Brand; countries: Country[] }) {
  return (
    <Step
      action={saveProfile}
      brand={brand.id}
      back="/setup?step=website"
      next="Looks right, continue"
    >
      <div className={styles.fields}>
        <div>
          <label htmlFor="name">Business name</label>
          <input id="name" name="name" defaultValue={brand.name ?? ""} maxLength={200} required />
        </div>
        <div>
          <label htmlFor="category">What you are, in the plural</label>
          <input
            id="category"
            name="category"
            defaultValue={brand.category ?? ""}
            placeholder="accountants"
            minLength={2}
            maxLength={100}
            aria-describedby="category-hint"
            required
          />
          <p id="category-hint" className="muted">
            As customers would ask: “the best accountants in Lahore”.
          </p>
        </div>
        <div>
          <label htmlFor="city">City</label>
          <input id="city" name="city" defaultValue={brand.city ?? ""} maxLength={100} />
        </div>
        <div>
          <label htmlFor="country">Country</label>
          <select id="country" name="country" defaultValue={brand.country ?? ""}>
            <option value="">Choose a country</option>
            {countries.map(({ code, name }) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
        </div>
      </div>
      <label htmlFor="aliases">Other names people use for you</label>
      <input
        id="aliases"
        name="aliases"
        defaultValue={brand.aliases.join(", ")}
        maxLength={1000}
        aria-describedby="aliases-hint"
      />
      <p id="aliases-hint" className="muted">
        Separate them with commas. Kyro looks for these names in the answers.
      </p>
    </Step>
  );
}

export function QuestionsForm({ brand, list }: { brand: string; list: QuestionList }) {
  const [rows, setRows] = useState(() => list.questions.map(({ id, text }) => ({ key: id, text })));
  return (
    <Step
      action={saveQuestions}
      brand={brand}
      back="/setup"
      next={list.can_measure ? "Start measuring" : "Save and continue"}
    >
      <ol className={styles.questions}>
        {rows.map(({ key, text }, index) => (
          <li key={key}>
            <label htmlFor={key} className="hidden-text">
              Question {index + 1}
            </label>
            <input id={key} name="question" defaultValue={text} minLength={5} maxLength={300} />
            <button
              type="button"
              aria-label={`Remove question ${index + 1}`}
              onClick={() => setRows(rows.filter((row) => row.key !== key))}
            >
              ✕
            </button>
          </li>
        ))}
      </ol>
      <div className="row">
        <button
          type="button"
          disabled={rows.length >= list.limit}
          onClick={() => setRows([...rows, { key: crypto.randomUUID(), text: "" }])}
        >
          Add a question
        </button>
        <span className="muted">
          {rows.length} of {list.limit} questions in your plan
        </span>
      </div>
      <p className="note info">
        {list.can_measure
          ? "Each question is asked once, with web search on. The questions can't be changed after that."
          : "Measuring is not switched on yet. Kyro saves your questions and shows the readiness of your site."}
      </p>
    </Step>
  );
}
