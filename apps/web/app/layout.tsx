import type { Metadata } from "next";
import type { ReactNode } from "react";

import "@fontsource-variable/archivo/wdth.css";
import { MENU_SCRIPT } from "@/lib/menu";
import { THEME_SCRIPT } from "@/lib/theme";

import "./globals.css";

export const metadata: Metadata = {
  title: "Kyro",
  description: "See how often AI assistants name your business, and improve it safely.",
  // Search engines index the site only once the launch checklist allows it (D-082).
  robots:
    process.env.PUBLIC_INDEXING === "true"
      ? { index: true, follow: true }
      : { index: false, follow: false },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    // The script below sets data-theme and data-menu before React starts.
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT + MENU_SCRIPT }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
