"use client";

import { useActionState } from "react";

import { askAgain, type FormState } from "./actions";

export function AskAgain({ brand, label }: { brand: string; label: string }) {
  const [state, action, pending] = useActionState<FormState, FormData>(askAgain, {});
  return (
    <form action={action}>
      <input type="hidden" name="brand" value={brand} />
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
