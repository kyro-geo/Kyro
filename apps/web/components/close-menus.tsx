"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useEffect } from "react";

/** A link inside an open menu changes the page without a full load, so the menu closes here. */
export function CloseMenus() {
  const path = usePathname();
  const query = useSearchParams();
  useEffect(() => {
    for (const menu of document.querySelectorAll<HTMLDetailsElement>("details[data-menu][open]"))
      menu.open = false;
  }, [path, query]);
  return null;
}
