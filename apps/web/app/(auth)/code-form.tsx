"use client";

import { useActionState } from "react";

import { enterCode, logOut, type AuthState } from "./actions";
import { keepFields } from "./auth-form";
import styles from "./auth.module.css";

export function CodeForm({ reset }: { reset: boolean }) {
  const [state, action, pending] = useActionState<AuthState, FormData>(enterCode, {});
  return (
    <>
      <h1>Enter your code</h1>
      <p className="muted">Open your authenticator app and type the 6 digits it shows for Kyro.</p>
      <form action={action} onSubmit={keepFields(action)}>
        {reset && <input type="hidden" name="next" value="reset" />}
        <label htmlFor="code">Code</label>
        <input
          id="code"
          name="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={9}
          required
        />
        {state.error && (
          <p className="note error" role="alert">
            {state.error}
          </p>
        )}
        <button className={`primary ${styles.submit}`} type="submit" disabled={pending}>
          {pending ? "One moment…" : "Continue"}
        </button>
      </form>
      <p className="muted">
        Lost your phone? Write to us from the email address of your account. We check that it is you
        before we turn two-factor sign-in off.
      </p>
      <form action={logOut}>
        <button type="submit">Use another account</button>
      </form>
    </>
  );
}
