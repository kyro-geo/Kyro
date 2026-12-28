"use client";

import Link from "next/link";
import { startTransition, useActionState, useState } from "react";

import { HumanCheck } from "@/components/human-check";
import { type PlanChoice, planQuery } from "@/lib/plan-choice";

import { logIn, resendConfirmation, signUp, type AuthState } from "./actions";
import styles from "./auth.module.css";
import { PasswordInput } from "./password-input";

const NOTICES: Record<string, string> = {
  confirmed: "Your email address is confirmed. Sign in to continue.",
  link: "This link has expired or was used before. Sign in, and we can send you a new one.",
  ended: "Your session has ended. Sign in again.",
  deleted: "Your account and its data are deleted. Any paid plan is stopped.",
};

const STRENGTH = ["", "Too short", "Fair", "Good", "Strong"];

/** Not `action`: React would empty the fields when the server refuses them. */
export const keepFields =
  (submit: (form: FormData) => void) => (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    startTransition(() => submit(form));
  };

/** A hint while typing. The server alone decides whether a password is accepted. */
export function passwordStrength(password: string): number {
  if (!password) return 0;
  if (password.length < 10) return 1;
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z\d]/].filter((kind) => kind.test(password));
  return password.length >= 16 || kinds.length > 2 ? (kinds.length > 1 ? 4 : 3) : kinds.length + 1;
}

export function AuthForm({
  mode,
  notice,
  site,
  siteKey,
  unchecked = false,
  choice,
}: {
  mode: "signup" | "login";
  notice?: string;
  site?: string;
  /** For the human check on sign-up. Null without `unchecked`: no new accounts here. */
  siteKey?: string | null;
  /** The human check is switched off (D-133). */
  unchecked?: boolean;
  /** The paid plan chosen on the public site: payment is next (D-134). */
  choice?: PlanChoice;
}) {
  const up = mode === "signup";
  const [state, action, pending] = useActionState<AuthState, FormData>(up ? signUp : logIn, {});
  const [strength, setStrength] = useState(0);
  const [human, setHuman] = useState(false);
  if (state.sentTo) return <CheckEmail email={state.sentTo} site={site} choice={choice} />;
  const query = choice ? `?${planQuery(choice)}` : "";
  const message = notice && NOTICES[notice];
  return (
    <>
      <nav className={styles.tabs} aria-label="Account">
        <Link href={`/login${query}`} aria-current={up ? undefined : "page"}>
          Sign in
        </Link>
        <Link href={`/signup${query}`} aria-current={up ? "page" : undefined}>
          Create account
        </Link>
      </nav>
      <h1>{up ? "Create your free account" : "Welcome back"}</h1>
      <p className="muted">
        {!up
          ? "Sign in to see your dashboard."
          : choice
            ? "You pay for your plan after you confirm your email."
            : "No card needed."}
      </p>
      {message && (
        <p className="note info" role="status">
          {message}
        </p>
      )}
      {choice && (
        <p className="note info">
          You chose <strong>{choice.plan === "pro" ? "Pro" : "Agency"}</strong>, paid{" "}
          {choice.period === "year" ? "yearly" : "monthly"} in {choice.currency}. Payment is the
          next step after {up ? "you confirm your email" : "you sign in"}.
        </p>
      )}
      {up && site && !choice && (
        <p className="muted">
          After you confirm your email, setup starts with <strong>{site}</strong>.
        </p>
      )}
      {up && !siteKey && !unchecked && (
        <p className="note" role="status">
          New accounts are not open right now. Try again later. If you have an account, you can sign
          in.
        </p>
      )}
      <form action={action} onSubmit={keepFields(action)}>
        <Carried site={up ? site : undefined} choice={choice} />
        {up && (
          <>
            <label htmlFor="full_name">Full name</label>
            <input
              id="full_name"
              name="full_name"
              autoComplete="name"
              maxLength={200}
              dir="auto"
              required
            />
          </>
        )}
        <label htmlFor="email">Work email</label>
        <input id="email" name="email" type="email" autoComplete="email" maxLength={254} required />
        <label htmlFor="password">Password</label>
        <PasswordInput
          id="password"
          name="password"
          autoComplete={up ? "new-password" : "current-password"}
          minLength={up ? 10 : undefined}
          maxLength={72}
          aria-describedby={up ? "password-hint" : undefined}
          onChange={up ? (event) => setStrength(passwordStrength(event.target.value)) : undefined}
          required
        />
        {up && (
          <>
            <div className={styles.strength} aria-hidden="true">
              {[1, 2, 3, 4].map((bar) => (
                <i key={bar} className={bar <= strength ? styles.on : undefined} />
              ))}
            </div>
            <p id="password-hint" className="muted">
              10 or more characters.{strength > 0 && ` ${STRENGTH[strength]}.`}
            </p>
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
            {siteKey && <HumanCheck siteKey={siteKey} attempt={state} onReady={setHuman} />}
          </>
        )}
        {!up && (
          <p className={styles.forgot}>
            <Link href="/forgot-password">Forgot password?</Link>
          </p>
        )}
        {state.error && (
          <p className="note error" role="alert">
            {state.error}
          </p>
        )}
        <button
          className={`primary ${styles.submit}`}
          type="submit"
          disabled={pending || (up && !unchecked && !human)}
        >
          {pending ? "One moment…" : up ? "Create account" : "Sign in"}
        </button>
      </form>
    </>
  );
}

/** What the visitor chose before this form, sent on with it. */
function Carried({ site, choice }: { site?: string; choice?: PlanChoice }) {
  return Object.entries({ site, ...choice }).map(
    ([name, value]) => value && <input key={name} type="hidden" name={name} value={value} />,
  );
}

function CheckEmail({
  email,
  site,
  choice,
}: {
  email: string;
  site?: string;
  choice?: PlanChoice;
}) {
  const [state, action, pending] = useActionState<AuthState, FormData>(resendConfirmation, {});
  return (
    <>
      <span className="tag warning">Step 2 of 2</span>
      <h1>Check your email</h1>
      <p className="muted">
        We sent a confirmation link to <strong>{email}</strong>. Kyro runs no AI measurement until
        your email is confirmed.
      </p>
      <form action={action}>
        <input type="hidden" name="email" value={email} />
        <Carried site={site} choice={choice} />
        <button type="submit" className={styles.submit} disabled={pending}>
          {pending ? "Sending…" : "Resend email"}
        </button>
      </form>
      {(state.error || state.resent) && (
        <p className={state.error ? "note error" : "note info"} role="status">
          {state.error ?? "If this address still needs confirming, a new link is on its way."}
        </p>
      )}
      {/* A full load, so the form starts empty. */}
      <p>
        <a href={choice ? `/signup?${planQuery(choice)}` : "/signup"}>Use a different email</a>
      </p>
    </>
  );
}
