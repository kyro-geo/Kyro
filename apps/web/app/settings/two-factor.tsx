"use client";

import { useActionState, useState } from "react";

import { confirmTwoFactor, startTwoFactor, turnOffTwoFactor, type TwoFactorSetup } from "./actions";
import { Outcome } from "./forms";
import styles from "./settings.module.css";

function CodeField({ id, label }: { id: string; label: string }) {
  return (
    <>
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        name="code"
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={9}
        required
      />
    </>
  );
}

/** Two-factor sign-in (FR-10.19, API-55, D-114). Both turning on and off need a code. */
export function TwoFactor({ on }: { on: boolean }) {
  return on ? <TurnOff /> : <TurnOn />;
}

function TurnOn() {
  const [setup, start, starting] = useActionState<TwoFactorSetup, FormData>(startTwoFactor, {});
  const [state, confirm, confirming] = useActionState(confirmTwoFactor, {});
  return (
    <div className={styles.line}>
      <div>
        <strong>Two-factor sign-in</strong>
        <div className="muted">Optional. A code from an authenticator app at each sign-in.</div>
      </div>
      <form action={start}>
        <button
          type="submit"
          className="switch"
          aria-label="Turn on two-factor sign-in"
          aria-pressed={Boolean(setup.factor)}
          disabled={starting || Boolean(setup.factor)}
        />
      </form>
      {(setup.error || setup.factor) && (
        <div className={styles.panel}>{setup.factor ? steps() : <Outcome state={setup} />}</div>
      )}
    </div>
  );
  function steps() {
    return (
      <form action={confirm} className={styles.confirm}>
        <input type="hidden" name="factor" value={setup.factor} />
        <p>
          1. Scan this picture with an authenticator app, such as Google Authenticator, Microsoft
          Authenticator or 1Password.
        </p>
        {/* eslint-disable-next-line @next/next/no-img-element -- a data: address, made for this page */}
        <img
          className={styles.qr}
          src={setup.qr}
          width={200}
          height={200}
          alt="QR code for your authenticator app. The key below does the same."
        />
        <p>
          Or type this key into the app: <code className={styles.key}>{setup.secret}</code>
        </p>
        <CodeField id="two-factor-code" label="2. Type the 6 digits that the app shows" />
        <p className="muted">
          Every other device is signed out when you turn it on. Keep the app: Kyro has no backup
          codes, and we can only turn this off after we check that it is you.
        </p>
        <Outcome state={state} />
        <button className="primary" type="submit" disabled={confirming}>
          {confirming ? "One moment…" : "Turn on"}
        </button>
      </form>
    );
  }
}

function TurnOff() {
  const [state, action, pending] = useActionState(turnOffTwoFactor, {});
  const [open, setOpen] = useState(false);
  return (
    <div className={styles.line}>
      <div>
        <strong>Two-factor sign-in</strong>
        <div className="muted">
          Kyro asks for a code from your authenticator app each time you sign in.
        </div>
      </div>
      <button
        type="button"
        className="switch"
        aria-label="Turn off two-factor sign-in"
        aria-pressed="true"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      />
      {open && (
        <div className={styles.panel}>
          <form action={action} className={styles.confirm}>
            <CodeField
              id="two-factor-off"
              label="To turn it off, type the code that your app shows"
            />
            <Outcome state={state} />
            <button type="submit" disabled={pending}>
              {pending ? "One moment…" : "Turn off"}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
