import Link from "next/link";

import { Logo } from "@/components/logo";

/** Unknown routes (FR-9.1, FR-9.7): a friendly page with a way back. */
export default function NotFound() {
  return (
    <main style={{ maxWidth: 560, margin: "0 auto", padding: "72px 16px", textAlign: "center" }}>
      <Logo size={40} />
      <h1 style={{ marginTop: 16 }}>Page not found</h1>
      <p style={{ color: "var(--color-muted)" }}>
        This page does not exist or has moved. The links below lead back.
      </p>
      <p style={{ display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap" }}>
        <Link href="/" className="button primary">
          Home
        </Link>
        <Link href="/docs" className="button">
          Documentation
        </Link>
        <Link href="/blog" className="button">
          Blog
        </Link>
      </p>
    </main>
  );
}
