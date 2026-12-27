import type { Metadata } from "next";
import Link from "next/link";

import { ADDRESS, COMPANY, CONTACT, LegalPage } from "../legal";

export const metadata: Metadata = {
  title: "Privacy Policy · Kyro",
  description: "What Kyro collects, why, who processes it and how to export or delete it. Draft.",
};

const PROCESSORS = [
  ["Supabase", "Database, sign-in and file storage", "Everything listed above"],
  [
    "OpenAI, Google (Gemini), Perplexity, Anthropic",
    "Answering the questions Kyro asks, reading the answers, and writing drafts",
    "Your questions with your city and country, public text from your pages, and facts you add. No email address or payment detail.",
  ],
  [
    "OpenRouter",
    "Passing your messages to the assistant on to its AI model",
    "Your message and the figures on your screens. No email address or payment detail.",
  ],
  ["Stripe", "USD card payments and invoices", "Your email, plan and payment details"],
  ["Safepay", "PKR payments", "Your email, plan and payment details"],
  ["Resend", "Sending emails", "Your email address and the email’s text"],
  [
    "Cloudflare (Turnstile)",
    "Checking that a person, not a program, signs up or starts a free scan",
    "Your IP address and technical details of your browser",
  ],
  ["Google", "Analytics and Search Console data, only if you connect them", "Read-only access"],
  ["GitHub", "Pull requests, only if you connect it", "The repository you choose"],
  [
    "[HOSTING PROVIDERS]",
    "Running the website, API and background jobs",
    "Everything listed above",
  ],
];

export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy Policy" updated="25 December 2026">
      <p>
        {COMPANY}, {ADDRESS}, runs Kyro and is responsible for your personal data. Contact:{" "}
        {CONTACT}. We aim to meet Pakistan’s data protection law and the GDPR. [STATUS OF PAKISTAN’S
        DATA PROTECTION LAW TO BE CONFIRMED BY THE TEAM.]
      </p>

      <h2>What we collect, and why</h2>
      <ul>
        <li>
          <strong>Account:</strong> your email address, name, country, currency and time zone, to
          run your account and show dates and prices correctly.
        </li>
        <li>
          <strong>Agreement:</strong> which version of the Terms and this policy you accepted, and
          when.
        </li>
        <li>
          <strong>Sign-in and security:</strong> sessions and sign-in events (time, device and IP
          address as recorded by the sign-in service), so you can see and end your sessions.
        </li>
        <li>
          <strong>Your website:</strong> the public pages Kyro reads, the questions you track, the
          AI answers to them, scores, and the drafts and changes you make. This is about your
          business, not about people, but it may include names published on your site.
        </li>
        <li>
          <strong>Connected accounts, only if you connect them:</strong> Google Analytics and Search
          Console totals (visits, channels, countries, clicks and searches), read-only; GitHub
          access to the one repository you choose. Google access tokens are stored encrypted and are
          never shown or exported.
        </li>
        <li>
          <strong>Billing:</strong> your plan, invoices, amounts and payment status. The payment
          provider keeps your card or wallet details; Kyro never sees the full card number.
        </li>
        <li>
          <strong>Emails we send:</strong> a record that an email was queued, sent or bounced. The
          record holds neither your address nor the text.
        </li>
        <li>
          <strong>Costs:</strong> the cost of every call Kyro makes to an AI provider, to keep the
          service within budget. These records hold no personal data.
        </li>
      </ul>
      <p>
        We do not sell personal data, do not use it for advertising, and do not use your content to
        train AI models. The site uses no analytics or advertising trackers (see the{" "}
        <Link href="/cookies">Cookie notice</Link>).
      </p>

      <h2>Who processes it for us</h2>
      <div style={{ overflowX: "auto" }}>
        <table>
          <caption>Service providers that process data for Kyro</caption>
          <thead>
            <tr>
              <th scope="col">Provider</th>
              <th scope="col">Purpose</th>
              <th scope="col">What they receive</th>
            </tr>
          </thead>
          <tbody>
            {PROCESSORS.map(([name, purpose, what]) => (
              <tr key={name}>
                <td>{name}</td>
                <td>{purpose}</td>
                <td>{what}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Kyro asks OpenAI not to store requests; OpenAI may still keep them for up to 30 days to
        detect abuse. Some providers process data outside Pakistan. [TRANSFER SAFEGUARDS AND DATA
        REGIONS TO BE CONFIRMED BY THE TEAM.]
      </p>

      <h2>How long we keep it</h2>
      <ul>
        <li>
          <strong>Measurement history</strong> (answers, scores, imported Google data) is kept for
          the period your plan includes, as shown on the <Link href="/pricing">pricing page</Link>.
          Today the job that deletes older history only counts it: until the team switches deletion
          on, older history is kept.
        </li>
        <li>
          <strong>Everything else</strong> is kept while your account exists.
        </li>
        <li>
          <strong>After you delete your account,</strong> we keep only: invoices, without a link to
          you, for accounting [RETENTION PERIOD TO BE CONFIRMED]; cost records, which hold no
          personal data; and a one-way hash (SHA-256) of your email address and website domain if
          they had a free trial or a free scan, so that it is not repeated.
        </li>
      </ul>

      <h2>Your rights</h2>
      <ul>
        <li>
          <strong>Export:</strong> Settings, Security &amp; data, Export my data gives one JSON file
          with the data Kyro keeps for your account, without access tokens and internal records.
        </li>
        <li>
          <strong>Correct:</strong> change your profile and email address in Settings.
        </li>
        <li>
          <strong>Delete:</strong> Settings, Security &amp; data, Delete account. Kyro first stops
          any paid plan at the payment provider; if that fails, nothing is deleted and you are told.
        </li>
        <li>
          <strong>Disconnect:</strong> you can disconnect Google or GitHub at any time, and choose
          whether to delete the imported data.
        </li>
        <li>
          <strong>Emails:</strong> every email except billing emails has a one-click unsubscribe
          link, and you can choose emails in Settings, Notifications.
        </li>
      </ul>
      <p>
        For anything else, or to complain, write to {CONTACT}. You may also complain to your data
        protection authority.
      </p>

      <h2>Security</h2>
      <p>
        Each account can reach only its own data, enforced in the database. Connections are
        encrypted. Our logs hold no personal data or tokens. Kyro reads only public pages and
        refuses addresses inside private networks.
      </p>

      <h2>Children</h2>
      <p>Kyro is a service for businesses and is not meant for children.</p>
    </LegalPage>
  );
}
