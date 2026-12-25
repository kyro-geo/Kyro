"use client";

import { useEffect, useRef, useState } from "react";

const SCRIPT = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";

type Turnstile = {
  render: (element: HTMLElement, options: Record<string, unknown>) => string | undefined;
  reset: (id: string) => void;
  remove: (id: string) => void;
};
declare global {
  interface Window {
    turnstile?: Turnstile;
  }
}

const SLOW_MS = 15_000;

let loading: Promise<Turnstile> | undefined;

/** One script for the page. A failed load can be tried again. */
function load(): Promise<Turnstile> {
  if (window.turnstile) return Promise.resolve(window.turnstile);
  loading ??= new Promise<Turnstile>((resolve, reject) => {
    const script = document.createElement("script");
    // A script that hangs never says so itself.
    setTimeout(() => reject(new Error("turnstile")), SLOW_MS);
    script.src = SCRIPT;
    script.async = true;
    script.onload = () =>
      window.turnstile ? resolve(window.turnstile) : reject(new Error("turnstile"));
    script.onerror = () => reject(new Error("turnstile"));
    document.head.append(script);
  }).catch((error: unknown) => {
    loading = undefined;
    throw error;
  });
  return loading;
}

/**
 * Cloudflare's check that a person is here (D-113). It puts the token in a hidden field, which the
 * server verifies. A token works once: pass a new `attempt` after each answer from the server.
 */
export function HumanCheck({
  siteKey,
  attempt,
  onReady,
}: {
  siteKey: string;
  attempt?: unknown;
  onReady?: (ready: boolean) => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const widget = useRef<string | undefined>(undefined);
  const ready = useRef(onReady);
  const [token, setToken] = useState("");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    ready.current = onReady;
  });
  useEffect(() => ready.current?.(Boolean(token)), [token]);

  useEffect(() => {
    let gone = false;
    load().then(
      (turnstile) => {
        if (gone || !box.current) return;
        const dark = getComputedStyle(document.documentElement).colorScheme === "dark";
        widget.current = turnstile.render(box.current, {
          sitekey: siteKey,
          theme: dark ? "dark" : "light",
          // "flexible" needs 300 px; the compact one fits the narrowest phones.
          size: box.current.clientWidth < 300 ? "compact" : "flexible",
          "response-field": false,
          callback: (value: string) => {
            setFailed(false);
            setToken(value);
          },
          "expired-callback": () => setToken(""),
          "error-callback": () => {
            setToken("");
            setFailed(true);
            return true;
          },
          "unsupported-callback": () => setFailed(true),
        });
      },
      () => !gone && setFailed(true),
    );
    return () => {
      gone = true;
      if (widget.current) window.turnstile?.remove(widget.current);
      widget.current = undefined;
    };
  }, [siteKey]);

  // The server used the token, whatever it answered.
  const last = useRef(attempt);
  useEffect(() => {
    if (last.current === attempt) return;
    last.current = attempt;
    setToken("");
    if (widget.current) window.turnstile?.reset(widget.current);
  }, [attempt]);

  return (
    <div className="human-check">
      <div ref={box} />
      <input type="hidden" name="human_proof" value={token} />
      {!token && !failed && (
        <p className="muted" role="status">
          Checking that you are a person…
        </p>
      )}
      {failed && (
        <p className="note error" role="alert">
          The check that you are a person could not load. Turn off any blocker for this page, then
          reload it.
        </p>
      )}
    </div>
  );
}
