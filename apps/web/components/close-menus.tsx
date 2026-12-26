"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useEffect } from "react";

const openMenus = () => document.querySelectorAll<HTMLDetailsElement>("details[data-menu][open]");

/** A link inside an open menu changes the page without a full load, so the menu closes here. It
 * also closes with Escape and with a press beside it. */
export function CloseMenus() {
  const path = usePathname();
  const query = useSearchParams();
  useEffect(() => {
    for (const menu of openMenus()) menu.open = false;
  }, [path, query]);
  useEffect(() => {
    const off = new AbortController();
    addEventListener(
      "keydown",
      (e) => {
        if (e.key !== "Escape") return;
        for (const menu of openMenus()) {
          menu.open = false;
          menu.querySelector("summary")?.focus();
        }
      },
      off,
    );
    addEventListener(
      "pointerdown",
      (e) => {
        for (const menu of openMenus())
          if (!(e.target instanceof Node && menu.contains(e.target))) menu.open = false;
      },
      off,
    );
    return () => off.abort();
  }, []);
  return null;
}
