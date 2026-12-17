import type { Metadata } from "next";
import type { ReactNode } from "react";

import "@fontsource-variable/inter";
import { THEME_SCRIPT } from "@/lib/theme";

import "./globals.css";

export const metadata: Metadata = {
  title: "Kyro",
  description: "See how often AI assistants name your business, and improve it safely.",
  // Nothing here is ready for customers or search engines yet. Remove this in Phase 9.
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    // The script below sets data-theme before React starts.
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
