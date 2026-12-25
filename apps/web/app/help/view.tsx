import Link from "next/link";

import { TicketText } from "@/components/ticket";
import type { SupportTicket } from "@/lib/api";
import { dateTime } from "@/lib/words";

import { AskForm, WriteBackForm } from "./forms";

const STATUS = {
  open: { text: "Waiting for the team", tone: "warning" },
  answered: { text: "Answered", tone: "success" },
  closed: { text: "Closed", tone: "" },
} as const;

/** "Talk to a human" and the status of each question (FR-8.7, S-14). */
export function HelpView({
  tickets,
  brand,
}: {
  tickets: SupportTicket[] | "error";
  brand?: string;
}) {
  return (
    <>
      <div>
        <h1>Help</h1>
        <p className="muted">
          How Kyro works is in the <Link href="/docs">Documentation</Link>. For anything else, ask
          the team.
        </p>
      </div>
      <section className="card" aria-labelledby="ask">
        <h2 id="ask">Talk to a human</h2>
        <AskForm brand={brand} />
      </section>
      <section className="card stack" aria-labelledby="asked">
        <h2 id="asked">Your questions</h2>
        {tickets === "error" ? (
          <p className="note error" role="alert">
            Your questions could not be loaded. Try again in a moment.
          </p>
        ) : tickets.length === 0 ? (
          <p className="muted">You have not asked anything yet.</p>
        ) : (
          tickets.map((ticket) => (
            <details key={ticket.id} open={ticket.status === "answered"}>
              <summary>
                {ticket.question.length > 80 ? `${ticket.question.slice(0, 80)}…` : ticket.question}{" "}
                <span className={`tag ${STATUS[ticket.status].tone}`}>
                  {STATUS[ticket.status].text}
                </span>{" "}
                <small className="muted">{dateTime(ticket.created_at)}</small>
              </summary>
              <div className="stack">
                <TicketText question={ticket.question} messages={ticket.messages} me="user" />
                {ticket.status !== "closed" && <WriteBackForm ticket={ticket.id} />}
              </div>
            </details>
          ))
        )}
      </section>
    </>
  );
}
