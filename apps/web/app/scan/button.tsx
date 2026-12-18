"use client";

import { useActionState } from "react";

import { scanAgain, type ScanState } from "./actions";

export function ScanAgain({ brand, scanning }: { brand: string; scanning: boolean }) {
  const [state, submit, pending] = useActionState<ScanState, FormData>(scanAgain, {});
  return (
    <form action={submit} className="row">
      <input type="hidden" name="brand" value={brand} />
      <button className="button" disabled={pending || scanning}>
        {scanning ? "Scanning…" : "Scan again"}
      </button>
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
    </form>
  );
}
