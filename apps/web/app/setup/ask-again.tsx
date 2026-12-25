"use client";

import { useActionState } from "react";

import { askAgain, type FormState } from "./actions";

export function AskAgain({
  brand,
  label,
  setup = false,
}: {
  brand: string;
  label: string;
  /** Pressed in setup, which goes on where it was. */
  setup?: boolean;
}) {
  const [state, action, pending] = useActionState<FormState, FormData>(askAgain, {});
  return (
    <form action={action}>
      <input type="hidden" name="brand" value={brand} />
      {setup && <input type="hidden" name="setup" value="1" />}
      <button type="submit" disabled={pending}>
        {pending ? "One moment…" : label}
      </button>
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
    </form>
  );
}
