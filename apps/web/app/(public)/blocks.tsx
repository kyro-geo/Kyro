import type { ReactNode } from "react";

import styles from "./public.module.css";

/** Text blocks of Documentation and articles: "p:", "h:", "l:" (grouped into a list) and "n:". */
export function Blocks({ blocks, heading = "h2" }: { blocks: string[]; heading?: "h2" | "h3" }) {
  const out: ReactNode[] = [];
  let list: string[] = [];
  const flush = (key: number) => {
    if (list.length)
      out.push(
        <ul key={`l${key}`}>
          {list.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>,
      );
    list = [];
  };
  const Heading = heading;
  blocks.forEach((block, i) => {
    const kind = block.slice(0, 2);
    const text = block.slice(2);
    if (kind === "l:") {
      list.push(text);
      return;
    }
    flush(i);
    if (kind === "h:") out.push(<Heading key={i}>{text}</Heading>);
    else if (kind === "n:")
      out.push(
        <p key={i} className={styles.note} role="note">
          <strong>Note.</strong> {text}
        </p>,
      );
    else out.push(<p key={i}>{text}</p>);
  });
  flush(blocks.length);
  return <>{out}</>;
}

export function published(day: string): string {
  return new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}
