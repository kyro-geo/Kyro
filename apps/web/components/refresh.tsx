"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useTransition } from "react";

/** Asks the server for the page again while a job is running, one request at a time. */
export function Refresh({ seconds = 3 }: { seconds?: number }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const waiting = useRef(false);
  useEffect(() => {
    waiting.current = pending;
  }, [pending]);
  useEffect(() => {
    const timer = setInterval(() => {
      if (!document.hidden && !waiting.current) start(() => router.refresh());
    }, seconds * 1000);
    return () => clearInterval(timer);
  }, [router, seconds]);
  return null;
}
