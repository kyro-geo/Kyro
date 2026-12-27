"use client";

import Link from "next/link";
import { startTransition, useActionState, useState } from "react";
import { useFormStatus } from "react-dom";

import { HumanCheck } from "@/components/human-check";
import { type PlanChoice, planQuery } from "@/lib/plan-choice";
import { PROVIDER_NAMES, PROVIDERS, type Provider } from "@/lib/providers";

import { continueWith, logIn, resendConfirmation, signUp, type AuthState } from "./actions";
import styles from "./auth.module.css";
import { PasswordInput } from "./password-input";

const NOTICES: Record<string, string> = {
  confirmed: "Your email address is confirmed. Sign in to continue.",
  link: "This link has expired or was used before. Sign in, and we can send you a new one.",
  ended: "Your session has ended. Sign in again.",
  deleted: "Your account and its data are deleted. Any paid plan is stopped.",
  oauth: "Sign-in with Google or GitHub did not finish. Try again, or use your email.",
  "google-off": "Google sign-in is not switched on yet. Use your email.",
  "github-off": "GitHub sign-in is not switched on yet. Use your email.",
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
      <p className={`muted ${styles.or}`}>or</p>
      <form action={continueWith} className={styles.providers}>
        <Carried choice={choice} />
        {PROVIDERS.map((provider) => (
          <ProviderButton key={provider} provider={provider} />
        ))}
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

function ProviderLogo({ provider }: { provider: Provider }) {
  if (provider === "google")
    return (
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
        <path
          d="M21.6 12.2c0-.7-.1-1.3-.2-1.9H12v3.7h5.4a4.6 4.6 0 0 1-2 3v2.5h3.2c1.9-1.7 3-4.3 3-7.3Z"
          fill="#4285F4"
        />
        <path
          d="M12 22c2.7 0 4.9-.9 6.6-2.4l-3.2-2.5c-.9.6-2 1-3.4 1a5.9 5.9 0 0 1-5.6-4.1H3.1v2.6A10 10 0 0 0 12 22Z"
          fill="#34A853"
        />
        <path d="M6.4 14a6 6 0 0 1 0-3.9V7.5H3.1a10 10 0 0 0 0 9L6.4 14Z" fill="#FBBC05" />
        <path
          d="M12 6a5.4 5.4 0 0 1 3.8 1.5l2.8-2.8A9.6 9.6 0 0 0 12 2 10 10 0 0 0 3.1 7.5L6.4 10A5.9 5.9 0 0 1 12 6Z"
          fill="#EA4335"
        />
      </svg>
    );
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
      <path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.45-1.15-1.11-1.46-1.11-1.46-.91-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.89 1.52 2.34 1.08 2.91.83.09-.65.35-1.09.63-1.34-2.22-.25-4.55-1.11-4.55-4.94 0-1.09.39-1.98 1.03-2.68-.1-.25-.45-1.27.1-2.65 0 0 .84-.27 2.75 1.02a9.5 9.5 0 0 1 5 0c1.91-1.29 2.75-1.02 2.75-1.02.55 1.38.2 2.4.1 2.65.64.7 1.03 1.59 1.03 2.68 0 3.84-2.34 4.68-4.57 4.93.36.31.68.92.68 1.85v2.74c0 .27.18.58.69.48A10 10 0 0 0 12 2Z" />
    </svg>
  );
}

/** Disabled while the provider's page loads, so a second click cannot start a second sign-in. */
function ProviderButton({ provider }: { provider: Provider }) {
  const { pending } = useFormStatus();
  return (
    <button
      type="submit"
      name="provider"
      value={provider}
      className={styles.provider}
      disabled={pending}
    >
      <ProviderLogo provider={provider} />
      Continue with {PROVIDER_NAMES[provider]}
    </button>
  );
}
