import type { ReactNode } from "react";

import { Icon } from "./icon";

/**
 * Extra explanation behind an "i": closed until it is pressed. `data-menu` lets CloseMenus close it
 * with Escape, a press beside it or a new page. `text` also shows the label, for a place without a
 * heading. Errors, missing data and warnings before a permanent action never go in here.
 */
export function Info({
  label,
  text = false,
  children,
}: {
  label: string;
  text?: boolean;
  children: ReactNode;
}) {
  return (
    <details className="info" data-menu>
      <summary aria-label={text ? undefined : `About ${label}`}>
        <Icon name="info" size={18} />
        {text && label}
      </summary>
      <div>{children}</div>
    </details>
  );
}

/** A card's heading with its explanation. */
export function Heading({
  id,
  title,
  about,
  children,
}: {
  id?: string;
  title: ReactNode;
  /** The name of the subject, when the heading is not plain text. */
  about?: string;
  children: ReactNode;
}) {
  return (
    <div className="titled">
      <h2 id={id}>{title}</h2>
      <Info label={about ?? String(title)}>{children}</Info>
    </div>
  );
}
