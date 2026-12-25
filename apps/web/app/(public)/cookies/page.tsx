import type { Metadata } from "next";

import { LegalPage } from "../legal";

export const metadata: Metadata = {
  title: "Cookie notice · Kyro",
  description: "The only cookies Kyro uses are the ones that keep you signed in. Draft.",
};

export default function CookiesPage() {
  return (
    <LegalPage title="Cookie notice" updated="25 December 2026">
      <p>
        Kyro uses only what it needs to work. There are no analytics, advertising or tracking
        cookies, so there is nothing to accept or refuse.
      </p>

      <h2>What we store in your browser</h2>
      <div style={{ overflowX: "auto" }}>
        <table>
          <caption>Storage Kyro uses</caption>
          <thead>
            <tr>
              <th scope="col">Name</th>
              <th scope="col">Type</th>
              <th scope="col">Purpose</th>
              <th scope="col">How long</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>
                <code>sb-…-auth-token</code>
              </td>
              <td>Cookie, strictly necessary, HTTP-only</td>
              <td>Keeps you signed in. Set only when you sign in.</td>
              <td>Until you sign out or the session ends</td>
            </tr>
            <tr>
              <td>
                <code>sb-…-auth-token-code-verifier</code>
              </td>
              <td>Cookie, strictly necessary</td>
              <td>
                Protects a sign-up, a password reset or a sign-in with Google or GitHub while it is
                in progress.
              </td>
              <td>Removed when it completes</td>
            </tr>
            <tr>
              <td>
                <code>theme</code>
              </td>
              <td>Local storage, not a cookie</td>
              <td>Remembers light or dark mode. It never leaves your device.</td>
              <td>Until you clear it</td>
            </tr>
          </tbody>
        </table>
      </div>

      <h2>The check that you are a person</h2>
      <p>
        The sign-up page and the first step of setup load Turnstile from Cloudflare, which looks at
        your browser to tell people from programs. It is needed for security, is not used for
        advertising, and may set a strictly necessary cookie of its own.
      </p>

      <h2>Payment pages</h2>
      <p>
        When you pay, you go to Stripe’s or Safepay’s own page, which sets its own cookies to
        process the payment and prevent fraud. Their policies apply there.
      </p>

      <h2>Changes</h2>
      <p>If Kyro ever adds an optional cookie, it will ask first and work fully if you say no.</p>
    </LegalPage>
  );
}
