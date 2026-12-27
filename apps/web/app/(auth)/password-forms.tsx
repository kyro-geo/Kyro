"use client";

import Link from "next/link";
import { useActionState } from "react";

import { requestReset, resetPassword, type AuthState } from "./actions";
import { keepFields } from "./auth-form";
import styles from "./auth.module.css";
import { PasswordInput } from "./password-input";

function Failure({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <p className="note error" role="alert">
      {message}
    </p>
  );
}

export function ForgotForm({ expired }: { expired?: boolean }) {
  const [state, action, pending] = useActionState<AuthState, FormData>(requestReset, {});
  if (state.sentTo)
    return (
      <>
        <h1>Check your email</h1>
        <p className="muted" role="status">
          If <strong>{state.sentTo}</strong> has a Kyro account, a link to choose a new password is
          on its way. Open it in this browser. It works once. If nothing arrives in a few minutes,
          look in your spam folder, then try again.
        </p>
        <p>
          {/* A full load, so the form starts empty. */}
          <a href="/forgot-password">Send it again</a>
        </p>
        <p>
          <Link href="/login">Back to sign in</Link>
        </p>
      </>
    );
  return (
    <>
      <h1>Reset your password</h1>
      <p className="muted">We send you a link to choose a new one.</p>
      {expired && (
        <p className="note" role="status">
          This link has expired, was used before, or was opened in another browser. Ask for a new
          one here, then open it in this browser.
        </p>
      )}
      <form action={action} onSubmit={keepFields(action)}>
        <label htmlFor="email">Work email</label>
        <input id="email" name="email" type="email" autoComplete="email" maxLength={254} required />
        <Failure message={state.error} />
        <button className={`primary ${styles.submit}`} type="submit" disabled={pending}>
          {pending ? "One moment…" : "Send reset link"}
        </button>
      </form>
      <p>
        <Link href="/login">Back to sign in</Link>
      </p>
    </>
  );
}

export function ResetForm() {
  const [state, action, pending] = useActionState<AuthState, FormData>(resetPassword, {});
  return (
    <>
      <h1>Choose a new password</h1>
      <p className="muted">Every other device is signed out when you save it.</p>
      <form action={action} onSubmit={keepFields(action)}>
        <label htmlFor="password">New password</label>
        <PasswordInput
          id="password"
          name="password"
          autoComplete="new-password"
          minLength={10}
          maxLength={72}
          aria-describedby="password-hint"
          required
        />
        <p id="password-hint" className="muted">
          10 or more characters.
        </p>
        <label htmlFor="confirm">Type it again</label>
        <PasswordInput
          id="confirm"
          name="confirm"
          autoComplete="new-password"
          minLength={10}
          maxLength={72}
          required
        />
        <Failure message={state.error} />
        <button className={`primary ${styles.submit}`} type="submit" disabled={pending}>
          {pending ? "One moment…" : "Save new password"}
        </button>
      </form>
    </>
  );
}
