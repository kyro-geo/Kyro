import "server-only";

import type { paths } from "@kyro/shared";

export type Readiness = paths["/api/ready"]["get"]["responses"][200]["content"]["application/json"];

const TIMEOUT_MS = 5000;

/** Reads the API's readiness. Returns null when the API cannot be reached or answers nonsense. */
export async function getReadiness(): Promise<Readiness | null> {
  const base = process.env.API_URL ?? "http://localhost:8000";
  try {
    const response = await fetch(`${base}/api/ready`, {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    // 503 also carries a readiness body: it says which service is down.
    if (!response.ok && response.status !== 503) return null;
    return (await response.json()) as Readiness;
  } catch {
    return null;
  }
}
