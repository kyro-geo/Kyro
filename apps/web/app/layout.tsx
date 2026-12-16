import type { Metadata } from "next";
import type { ReactNode } from "react";

import "@fontsource-variable/inter";
import "./globals.css";

export const metadata: Metadata = {
  title: "Kyro",
  description: "See how often AI assistants name your business, and improve it safely.",
  // Nothing here is ready for customers or search engines yet. Remove this in Phase 9.
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
