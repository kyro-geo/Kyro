import type { ReactNode } from "react";

import styles from "./public.module.css";

/** Text blocks of Documentation and articles: "p:", "h:", "n:", and "l:" (list) or "s:" (numbered
 * steps), which are grouped. A short term before a colon stands out in a list. */
export function Blocks({ blocks, heading = "h2" }: { blocks: string[]; heading?: "h2" | "h3" }) {
  const out: ReactNode[] = [];
  let list: string[] = [];
  let List: "ul" | "ol" = "ul";
  const flush = (key: number) => {
    if (list.length)
      out.push(
        <List key={`l${key}`}>
          {list.map((item) => (
            <li key={item}>
              <Item text={item} />
            </li>
          ))}
        </List>,
      );
    list = [];
  };
  const Heading = heading;
  blocks.forEach((block, i) => {
    const kind = block.slice(0, 2);
    const text = block.slice(2);
    if (kind === "l:" || kind === "s:") {
      const next = kind === "s:" ? "ol" : "ul";
      if (next !== List) flush(i);
      List = next;
      list.push(text);
      return;
    }
    flush(i);
    if (kind === "h:")
      out.push(
        <Heading key={i} id={anchor(text)}>
          {text}
        </Heading>,
      );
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

/** The address of a heading inside its page. */
export const anchor = (heading: string) =>
  heading
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

function Item({ text }: { text: string }) {
  const term = /^[^:.]{2,60}(?=: )/.exec(text)?.[0];
  if (!term) return text;
  return (
    <>
      <strong>{term}</strong>
      {text.slice(term.length)}
    </>
  );
}

export function published(day: string): string {
  return new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}
