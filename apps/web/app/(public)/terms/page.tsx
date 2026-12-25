import type { Metadata } from "next";
import Link from "next/link";

import { ADDRESS, COMPANY, CONTACT, LegalPage } from "../legal";

export const metadata: Metadata = {
  title: "Terms of Service · Kyro",
  description: "The terms for using Kyro. Draft, to be reviewed by the team.",
};

export default function TermsPage() {
  return (
    <LegalPage title="Terms of Service" updated="25 December 2026">
      <h2>1. Who we are</h2>
      <p>
        Kyro is operated by {COMPANY}, {ADDRESS} (“Kyro”, “we”). You can reach us at {CONTACT}.
        These terms apply when you create an account or use the service.
      </p>

      <h2>2. What Kyro does</h2>
      <p>
        Kyro reads the public pages of a website you name, asks AI assistants (through their
        official APIs) questions that buyers might ask, records whether your business is named, and
        suggests changes. Kyro drafts content; you decide what to publish.
      </p>
      <ul>
        <li>
          Kyro never publishes to your website, never posts on forums or social sites, never submits
          listings and never sends emails or review requests for you.
        </li>
        <li>
          When you connect GitHub, Kyro can open a pull request on a repository you choose. It never
          merges it and never writes to your default branch.
        </li>
        <li>
          Answers from AI APIs can differ from what the consumer apps show. Kyro labels this on the
          screens where it matters.
        </li>
      </ul>

      <h2>3. No guaranteed results</h2>
      <p>
        Kyro cannot guarantee rankings, mentions in AI answers, traffic, leads or customers. AI
        answers change from run to run and the assistants change their models and sources. Every
        score comes with a confidence band, and a result can be “No visible change yet” or
        “Unclear”. A change observed after you publish is not proof that the change caused it.
      </p>

      <h2>4. Your account</h2>
      <ul>
        <li>You must give a working email address and confirm it before Kyro measures anything.</li>
        <li>Keep your sign-in details safe. You are responsible for activity on your account.</li>
        <li>
          Only add websites you own or are allowed to manage. Kyro reads only public pages and
          follows each site’s robots.txt.
        </li>
        <li>
          One free trial is given per email address and per website domain. Creating accounts to
          repeat a trial or a free scan is not allowed. Each website gets one free scan.
        </li>
      </ul>

      <h2>5. Plans, payments and credits</h2>
      <p>
        Prices, limits and credit costs are shown on the <Link href="/pricing">pricing page</Link>,
        which reads them from the same configuration that the service enforces.
      </p>
      <ul>
        <li>
          Payments in USD are taken by Stripe and in PKR by Safepay. Kyro does not see or store your
          full card number. Today both run in test mode: no real payment is taken.
        </li>
        <li>
          Card subscriptions renew each month or year until you cancel. PKR plans are paid one
          period at a time and do not renew by themselves; we send a reminder before a period ends.
        </li>
        <li>
          Upgrades apply at once with a prorated charge. Downgrades apply at the next billing date;
          questions above the new limit are paused, not deleted.
        </li>
        <li>
          You can cancel at any time. Access continues to the end of the paid period, then the
          account moves to the Free plan and keeps its data, within the Free plan’s history limit.
        </li>
        <li>
          If a payment fails, the plan keeps working for a 7-day grace period. If nothing is paid by
          then, the account moves to Free.
        </li>
        <li>
          Kyro stops at a limit and never charges overages. Credits pay only for AI writing; the
          monthly credits do not roll over; top-up credits last 12 months.
        </li>
        <li>Taxes: [TAX TREATMENT TO BE CONFIRMED BY THE TEAM].</li>
      </ul>
      <p>
        Refunds are described in the <Link href="/refunds">Refund Policy</Link>.
      </p>

      <h2>6. Acceptable use</h2>
      <ul>
        <li>Do not use Kyro to create fake reviews, spam, or misleading claims.</li>
        <li>Do not try to break, overload or get around the limits of the service.</li>
        <li>Do not paste content you have no right to use.</li>
      </ul>
      <p>We may suspend an account that breaks these rules, and we will tell you why.</p>

      <h2>7. Your content</h2>
      <p>
        You keep the rights to your website, your facts and the drafts Kyro prepares for you. Check
        every draft before you publish it: Kyro marks facts it could not verify with placeholders
        such as [ADD VERIFIED STAT], and you are responsible for what you publish.
      </p>

      <h2>8. Your data</h2>
      <p>
        How we handle personal data is in the <Link href="/privacy">Privacy Policy</Link>. You can
        export your data or delete your account from Settings at any time.
      </p>

      <h2>9. Availability and liability</h2>
      <p>
        We work to keep Kyro running, but AI providers, Google and payment providers can be
        unavailable. When one engine is down, its numbers are marked “not updated” and the rest
        keeps working. [LIMITATION OF LIABILITY TO BE WRITTEN WITH THE LEGAL REVIEW.]
      </p>

      <h2>10. Changes to these terms</h2>
      <p>
        We will email account owners before a material change takes effect. The date at the top
        shows the last change.
      </p>

      <h2>11. Law</h2>
      <p>[GOVERNING LAW AND COURTS TO BE CONFIRMED BY THE TEAM].</p>
    </LegalPage>
  );
}
