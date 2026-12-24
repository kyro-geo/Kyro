"use client";

import { type KeyboardEvent, type ReactNode, useId, useState } from "react";

type Tab = { id: string; label: string; panel: ReactNode };

/** Tabs inside a card. Arrow keys move between them; the panels stay in the page, so nothing typed is lost. */
export function Tabs({ label, tabs, start }: { label: string; tabs: Tab[]; start?: string }) {
  const base = useId();
  const [at, setAt] = useState(start ?? tabs[0]?.id);
  const move = (event: KeyboardEvent<HTMLButtonElement>) => {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const next = tabs[(tabs.findIndex((t) => t.id === at) + step + tabs.length) % tabs.length];
    if (!next) return;
    setAt(next.id);
    document.getElementById(`${base}-${next.id}`)?.focus();
  };
  return (
    <>
      <div className="tabs" role="tablist" aria-label={label}>
        {tabs.map((tab) => (
          <button
            key={tab.id}
            id={`${base}-${tab.id}`}
            type="button"
            role="tab"
            aria-selected={tab.id === at}
            aria-controls={`${base}-${tab.id}-panel`}
            tabIndex={tab.id === at ? 0 : -1}
            onClick={() => setAt(tab.id)}
            onKeyDown={move}
          >
            {tab.label}
          </button>
        ))}
      </div>
      {tabs.map((tab) => (
        <div
          key={tab.id}
          id={`${base}-${tab.id}-panel`}
          role="tabpanel"
          aria-labelledby={`${base}-${tab.id}`}
          hidden={tab.id !== at}
        >
          {tab.panel}
        </div>
      ))}
    </>
  );
}
