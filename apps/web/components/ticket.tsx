import type { SupportTicket } from "@/lib/api";
import { dateTime } from "@/lib/words";

import styles from "./ticket.module.css";

/** A ticket's question and messages, as plain text with its line breaks. Never as HTML (SEC-9). */
export function TicketText({
  question,
  messages,
  me,
}: {
  question: string;
  messages: SupportTicket["messages"];
  me: "user" | "team";
}) {
  const names = { user: me === "user" ? "You" : "Customer", team: "Kyro team" };
  return (
    <ul className={styles.thread}>
      <li>
        <strong>{names.user}</strong>
        <p>{question}</p>
      </li>
      {messages.map((message, index) => (
        <li key={index} className={message.author === "team" ? styles.team : undefined}>
          <strong>{names[message.author]}</strong>{" "}
          <small className="muted">{dateTime(message.created_at)}</small>
          <p>{message.body}</p>
        </li>
      ))}
    </ul>
  );
}
