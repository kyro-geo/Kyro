import type { Metadata } from "next";

import { Compare } from "./compare";

export const metadata: Metadata = { title: "Vitrine layouts · Kyro", robots: { index: false } };

/** Vitrine on the product's own layout, beside Vitrine on its own. Removed when one is chosen. */
export default async function ComparePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { screen, mode, size } = await searchParams;
  return (
    <Compare
      screen={screen === "dashboard" ? "dashboard" : "home"}
      mode={mode === "dark" ? "dark" : "light"}
      size={size === "phone" ? "phone" : "desktop"}
    />
  );
}
