"use client";

import Link from "next/link";
import { useActionState } from "react";

import { logIn, resendConfirmation, signUp, type AuthState } from "./actions";
import styles from "./auth.module.css";

const NOTICES: Record<string, string> = {
  confirmed: "Your email address is confirmed. Sign in to continue.",
  link: "This link has expired or was used before. Sign in, and we can send you a new one.",
  ended: "Your session has ended. Sign in again.",
};

export function AuthForm({ mode, notice }: { mode: "signup" | "login"; notice?: string }) {
  const up = mode === "signup";
  const [state, action, pending] = useActionState<AuthState, FormData>(up ? signUp : logIn, {});
  if (state.sentTo) return <CheckEmail email={state.sentTo} />;
  const message = notice && NOTICES[notice];
  return (
    <>
      <nav className={styles.tabs} aria-label="Account">
        <Link href="/login" aria-current={up ? undefined : "page"}>
          Sign in
        </Link>
        <Link href="/signup" aria-current={up ? "page" : undefined}>
          Create account
        </Link>
      </nav>
      <h1>{up ? "Create your free account" : "Welcome back"}</h1>
      <p className="muted">
        {up ? "No card needed." : "Sign in to see your dashboard."}
      </p>
      {message && (
        <p className="note info" role="status">
          {message}
        </p>
      )}
      <form action={action}>
        <label htmlFor="email">Work email</label>
        <input id="email" name="email" type="email" autoComplete="email" maxLength={254} required />
        <label htmlFor="password">Password</label>
        <input
          id="password"
          name="password"
          type="password"
          autoComplete={up ? "new-password" : "current-password"}
          minLength={up ? 10 : undefined}
          maxLength={72}
          aria-describedby={up ? "password-hint" : undefined}
          required
        />
        {up && (
          <p id="password-hint" className="muted">
            10 or more characters.
          </p>
        )}
        {state.error && (
          <p className="note error" role="alert">
            {state.error}
          </p>
        )}
        <button className={`primary ${styles.submit}`} type="submit" disabled={pending}>
          {pending ? "One moment…" : up ? "Create account" : "Sign in"}
        </button>
      </form>
    </>
  );
}

function CheckEmail({ email }: { email: string }) {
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
        <a href="/signup">Use a different email</a>
      </p>
    </>
  );
}
