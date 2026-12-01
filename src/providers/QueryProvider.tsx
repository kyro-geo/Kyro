"use client";
import { QueryClient, QueryClientProvider, dehydrate, hydrate } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { ApiError } from "@/lib/api/client";
import { getSupabase } from "@/lib/supabase";

// Saved API responses survive reloads, so repeat visits paint instantly from
// cache while React Query refetches in the background (the Render API can take
// 30–60 s to wake up). Bump the version to drop old caches after shape changes.
const STORE_KEY = "kyro-query-cache-v1";
const MAX_AGE = 24 * 60 * 60 * 1000;

function makeClient() {
  const client = new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 60_000,
        gcTime: MAX_AGE,
        refetchOnWindowFocus: false,
        // Never retry client errors (plan limits, validation, auth).
        retry: (count, err) => !(err instanceof ApiError && err.status < 500) && count < 2,
      },
    },
  });
  return client;
}

/** Load the saved cache after mount (doing it during render would break SSR hydration). */
function restore(client: QueryClient) {
  try {
    const raw = localStorage.getItem(STORE_KEY);
    if (raw) {
      const { at, state } = JSON.parse(raw);
      if (Date.now() - at < MAX_AGE) hydrate(client, state);
      else localStorage.removeItem(STORE_KEY);
    }
  } catch { localStorage.removeItem(STORE_KEY); }
}

export function QueryProvider({ children }: { children: ReactNode }) {
  const [client] = useState(makeClient);

  useEffect(() => {
    restore(client);
    let timer: ReturnType<typeof setTimeout> | undefined;
    const save = () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        try {
          const state = dehydrate(client, { shouldDehydrateQuery: (q) => q.state.status === "success" });
          localStorage.setItem(STORE_KEY, JSON.stringify({ at: Date.now(), state }));
        } catch { /* storage full or blocked: skip */ }
      }, 1000);
    };
    const unsub = client.getQueryCache().subscribe(save);
    // Per-user data must not leak to the next person on this device.
    const { data } = getSupabase().auth.onAuthStateChange((event) => {
      if (event === "SIGNED_OUT") {
        client.removeQueries({ predicate: (q) => q.queryKey[0] !== "plans" });
        save();
      }
    });
    return () => { unsub(); data.subscription.unsubscribe(); clearTimeout(timer); };
  }, [client]);

  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
