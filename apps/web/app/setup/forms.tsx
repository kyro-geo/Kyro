"use client";

import Link from "next/link";
import { startTransition, useActionState, useState, type ReactNode } from "react";

import { HumanCheck } from "@/components/human-check";
import type { Brand, QuestionList } from "@/lib/api";
import type { Country } from "@/lib/words";

import {
  addWebsite,
  finishSetup,
  saveProfile,
  saveQuestions,
  startAnalysis,
  scanAgain,
  type FormState,
} from "./actions";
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
  brand,
  countries,
  typed,
  replaces,
  back,
  siteKey,
  closed,
  askTerms = false,
}: {
  /** The brand in setup, on "Back": its address and details are filled in. */
  brand?: Brand;
  countries: Country[];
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
      back={back ?? (brand ? "/setup" : "/")}
      next="Analyze"
      siteKey={siteKey}
      closed={closed}
    >
      {replaces && <input type="hidden" name="replaces" value={replaces} />}
      <label htmlFor="url">Website</label>
      <input
        id="url"
        name="url"
        defaultValue={brand?.domain ?? typed}
        placeholder="yourbusiness.com"
        autoComplete="url"
        autoCapitalize="none"
        spellCheck={false}
        maxLength={2048}
        required
      />
      <details className={styles.advanced}>
        <summary>Advanced details (optional)</summary>
        <p className="muted">
          Kyro reads these from your site when you leave them empty. What you write here is kept as
          facts from you, which drafts may use.
        </p>
        <div className={styles.fields}>
          <Field name="name" label="Business name" value={brand?.name} length={200} />
          <Services value={brand?.services} />
          <Field name="city" label="City" value={brand?.city} length={100} />
          <CountryField countries={countries} value={brand?.country} />
          <Field
            name="customers"
            label="Target customers"
            value={brand?.customers}
            hint="e.g. small businesses"
            length={200}
          />
          <div>
            <label htmlFor="founded_year">Year founded</label>
            <input
              id="founded_year"
              name="founded_year"
              type="number"
              min={1000}
              max={new Date().getFullYear()}
              defaultValue={brand?.founded_year ?? ""}
            />
          </div>
          <Field
            name="known_competitors"
            label="Known competitors"
            value={brand?.known_competitors.join(", ")}
            hint="Separate them with commas"
            length={1000}
          />
        </div>
      </details>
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

function Field(props: {
  name: string;
  label: string;
  value?: string | null;
  hint?: string;
  length: number;
}) {
  return (
    <div>
      <label htmlFor={props.name}>{props.label}</label>
      <input
        id={props.name}
        name={props.name}
        defaultValue={props.value ?? ""}
        placeholder={props.hint ?? "Read from your site"}
        maxLength={props.length}
      />
    </div>
  );
}

const Services = ({ value }: { value?: string[] }) => (
  <Field
    name="services"
    label="Services"
    value={value?.join(", ")}
    hint="e.g. tax filing, audit"
    length={1000}
  />
);

function CountryField({ countries, value }: { countries: Country[]; value?: string | null }) {
  return (
    <div>
      <label htmlFor="country">Country</label>
      <select id="country" name="country" defaultValue={value ?? ""}>
        <option value="">Choose a country</option>
        {countries.map(({ code, name }) => (
          <option key={code} value={code}>
            {name}
          </option>
        ))}
      </select>
    </div>
  );
}

export function FinishForm({ brand }: { brand: string }) {
  return (
    <Step
      action={finishSetup}
      brand={brand}
      back="/setup?step=connections"
      next="Go to dashboard"
    />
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
        <CountryField countries={countries} value={brand.country} />
        <Services value={brand.services} />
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

const OWN = "Your own questions";
type Row = { key: string; text: string; topic: string; chosen: boolean; own: boolean };

/** FR-2.12: every suggestion in its topic, with the recommended ones chosen. The server counts
 * again: this counter only mirrors the plan. */
/** Free: the recommended questions as they are. The server refuses another list (FR-2.12). */
export function RecommendedForm({ brand, list }: { brand: string; list: QuestionList }) {
  return (
    <Step
      action={startAnalysis}
      brand={brand}
      back="/setup?step=profile"
      next={list.can_measure ? "Run analysis" : "Continue"}
    >
      <ol aria-label="Recommended questions">
        {list.questions.map((question) => (
          <li key={question.id}>{question.text}</li>
        ))}
      </ol>
      {!list.can_measure && (
        <p className="note info">
          Measuring is not switched on yet. Kyro saves your questions and shows the readiness of
          your site.
        </p>
      )}
    </Step>
  );
}

export function QuestionsForm({ brand, list }: { brand: string; list: QuestionList }) {
  const [rows, setRows] = useState<Row[]>(() => {
    return [
      ...list.questions.map(({ id, text, topic, own }) => ({
        key: id,
        text,
        topic: topic ?? OWN,
        chosen: true,
        own,
      })),
      ...list.ideas.map(({ text, topic }) => ({
        key: text,
        text,
        topic,
        chosen: false,
        own: false,
      })),
    ];
  });
  const [more, setMore] = useState<string[]>([]);
  const chosen = rows.filter((row) => row.chosen).length;
  const topics = [...new Set([...rows.map((row) => row.topic), ...more])];
  const set = (key: string, change: Partial<Row>) =>
    setRows(rows.map((row) => (row.key === key ? { ...row, ...change } : row)));
  const all = (topic: string, wanted: boolean) => {
    let room = list.limit - chosen;
    setRows(
      rows.map((row) => {
        if (row.topic !== topic || row.chosen === wanted || (wanted && room-- <= 0)) return row;
        return { ...row, chosen: wanted };
      }),
    );
  };
  const add = (topic: string, text: string) =>
    setRows([
      ...rows,
      { key: crypto.randomUUID(), text, topic, chosen: chosen < list.limit, own: true },
    ]);
  return (
    <Step
      action={saveQuestions}
      brand={brand}
      back="/setup?step=profile"
      next={list.can_measure ? "Run analysis" : "Save and continue"}
    >
      <p className={`row ${styles.counter}`} role="status">
        <strong>
          {chosen} / {list.limit} selected
        </strong>
        {chosen >= list.limit && (
          <span className="muted">
            Your plan is full. Clear one to choose another, or{" "}
            <Link href="/settings?tab=billing">see the plans</Link>.
          </span>
        )}
      </p>
      {topics.map((topic) => (
        <Topic
          key={topic}
          topic={topic}
          rows={rows.filter((row) => row.topic === topic)}
          full={chosen >= list.limit}
          onChoose={(key, value) => set(key, { chosen: value })}
          onText={(key, text) => set(key, { text })}
          onAll={(value) => all(topic, value)}
          onAdd={(text) => add(topic, text)}
        />
      ))}
      <AddLine
        label="New topic"
        button="Add topic"
        onAdd={(name) => setMore(topics.includes(name) ? more : [...more, name])}
        length={100}
      />
      <p className="note info">
        {list.can_measure
          ? "Each chosen question is asked now, with web search on. The questions can't be changed after that."
          : "Measuring is not switched on yet. Kyro saves your questions and shows the readiness of your site."}
      </p>
    </Step>
  );
}

function Topic(props: {
  topic: string;
  rows: Row[];
  full: boolean;
  onChoose: (key: string, chosen: boolean) => void;
  onText: (key: string, text: string) => void;
  onAll: (chosen: boolean) => void;
  onAdd: (text: string) => void;
}) {
  const { topic, rows, full } = props;
  const chosen = rows.filter((row) => row.chosen).length;
  return (
    <details open className={styles.topic}>
      <summary>
        <strong>{topic}</strong>{" "}
        <span className="muted">
          {chosen} of {rows.length} selected
        </span>
      </summary>
      <div className="row">
        <button
          type="button"
          className="link"
          aria-label={`Select all in ${topic}`}
          onClick={() => props.onAll(true)}
          disabled={full}
        >
          Select all
        </button>
        <button
          type="button"
          className="link"
          aria-label={`Deselect all in ${topic}`}
          onClick={() => props.onAll(false)}
        >
          Deselect all
        </button>
      </div>
      <ul className={styles.questions}>
        {rows.map((row, index) => (
          <li key={row.key}>
            <input
              type="checkbox"
              aria-label={`Ask: ${row.text}`}
              checked={row.chosen}
              disabled={full && !row.chosen}
              onChange={(event) => props.onChoose(row.key, event.target.checked)}
            />
            {row.chosen ? (
              <>
                <input
                  name="question"
                  aria-label={`${topic}, question ${index + 1}`}
                  value={row.text}
                  onChange={(event) => props.onText(row.key, event.target.value)}
                  minLength={5}
                  maxLength={300}
                />
                <input type="hidden" name="topic" value={topic === OWN ? "" : topic} />
              </>
            ) : (
              <span className="muted">{row.text}</span>
            )}
            {row.own && <span className="tag">yours</span>}
          </li>
        ))}
      </ul>
      <AddLine
        label={`Add a question to ${topic}`}
        button="Add"
        onAdd={props.onAdd}
        length={300}
        least={5}
      />
    </details>
  );
}

function AddLine({
  label,
  button,
  onAdd,
  length,
  least = 2,
}: {
  label: string;
  button: string;
  onAdd: (text: string) => void;
  length: number;
  least?: number;
}) {
  const [text, setText] = useState("");
  const typed = text.trim();
  const send = () => {
    if (typed.length < least) return;
    onAdd(typed);
    setText("");
  };
  return (
    <div className={`row ${styles.add}`}>
      <input
        aria-label={label}
        placeholder={`${label}…`}
        value={text}
        maxLength={length}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          // Not the form: that would start the measurement.
          event.preventDefault();
          send();
        }}
      />
      <button type="button" onClick={send} disabled={typed.length < least}>
        {button}
      </button>
    </div>
  );
}
