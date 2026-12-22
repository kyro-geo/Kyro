import type { Metadata } from "next";
import Link from "next/link";

import { CONTACT, LegalPage } from "../legal";

export const metadata: Metadata = {
  title: "Refund Policy · Kyro",
  description: "Cancelling, credits and refunds at Kyro. Draft, to be reviewed by the team.",
};

export default function RefundsPage() {
  return (
    <LegalPage title="Refund Policy" updated="23 December 2026">
      <p>
        Kyro does not take real payments yet: Stripe and Safepay run in test mode. This policy
        describes how refunds will work when payments open.
      </p>

      <h2>Try before you pay</h2>
      <p>
        A new account gets a free Starter trial with no card, once per email address and website
        domain. The trial length is shown on the <Link href="/pricing">pricing page</Link>. When it
        ends, the account moves to the Free plan unless you choose a plan.
      </p>

      <h2>Cancelling</h2>
      <ul>
        <li>You can cancel at any time in Settings, Plan &amp; billing. There is no fee.</li>
        <li>
          Access continues until the end of the period you paid for, then the account moves to Free.
          Your data is kept within the Free plan’s history limit.
        </li>
        <li>PKR plans are paid one period at a time and simply end if you do not pay again.</li>
      </ul>

      <h2>Money refunds</h2>
      <ul>
        <li>If you were charged twice or charged in error, we refund the extra charge in full.</li>
        <li>
          [POLICY FOR PARTLY USED PERIODS TO BE DECIDED BY THE TEAM.] Until it is decided, we do not
          refund the unused part of a period you cancel, because access continues to its end.
        </li>
        <li>
          Refunds go back through the provider that took the payment (Stripe or Safepay). The time
          to reach your account depends on your bank or wallet.
        </li>
        <li>
          A refunded payment removes what it bought: refunded top-up credits can no longer be spent.
        </li>
      </ul>

      <h2>Credits</h2>
      <ul>
        <li>The cost in credits is shown before you generate anything.</li>
        <li>Credits are reserved when generation starts and charged only on delivery.</li>
        <li>
          Credits are returned automatically if the AI provider fails, or if you reject every edit
          Kyro proposed for a page.
        </li>
        <li>A retry never charges twice. Kyro never charges overages.</li>
      </ul>

      <h2>Ask for a refund</h2>
      <p>Write to {CONTACT} with your account email and the invoice number.</p>
    </LegalPage>
  );
}
