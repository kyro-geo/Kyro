"use client";

import { useLinkStatus } from "next/link";

/** Inside a link to the same screen, for example a tab: a sign that its page is on its way. */
export function Pending() {
  const { pending } = useLinkStatus();
  return pending ? <span aria-hidden="true"> …</span> : null;
}
