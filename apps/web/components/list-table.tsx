"use client";

import { type ReactNode, useId, useState } from "react";

export type ListRow = {
  id: string;
  /** What the search looks in. */
  text: string;
  status: string;
  /** One value for each sort choice. */
  sort: Record<string, string | number>;
  /** The table row itself, drawn on the server. */
  row: ReactNode;
};
export type SortChoice = { key: string; label: string; descending?: boolean };

const STATUSES = [
  { id: "open", label: "Open" },
  { id: "in_progress", label: "In progress" },
  { id: "done", label: "Done" },
  { id: "verified", label: "Verified" },
];

/**
 * A table with search, a status filter and a sort. It only hides and orders rows that the server
 * sent: it never asks for others, and the first choice keeps the server's order.
 */
export function ListTable({
  noun,
  rows,
  sorts = [],
  heading,
  children,
}: {
  /** The plural name of the rows, for example "topics". */
  noun: string;
  rows: ListRow[];
  sorts?: SortChoice[];
  /** The section's heading. With it, the search sits at its right and nothing else shows. */
  heading?: ReactNode;
  /** The table's head. */
  children: ReactNode;
}) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("");
  const id = useId();
  const words = query.toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const shown = rows.filter((row) => {
    const text = row.text.toLocaleLowerCase();
    return (!status || row.status === status) && words.every((word) => text.includes(word));
  });
  const choice = sorts.find((s) => s.key === sort);
  if (choice) {
    const sign = choice.descending ? -1 : 1;
    shown.sort((a, b) => {
      const [x, y] = [a.sort[choice.key], b.sort[choice.key]];
      return typeof x === "number" && typeof y === "number"
        ? sign * (x - y)
        : sign * String(x).localeCompare(String(y));
    });
  }
  const statuses = STATUSES.filter((s) => rows.some((row) => row.status === s.id));
  return (
    <>
      {heading && (
        <div className="row list-tools">
          <div>{heading}</div>
          {rows.length > 1 && (
            <input
              type="search"
              className="push"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={`Search ${noun}…`}
              aria-label={`Search ${noun}`}
            />
          )}
        </div>
      )}
      {!heading && rows.length > 1 && (
        <div className="row list-tools">
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={`Search ${noun}…`}
            aria-label={`Search ${noun}`}
          />
          <span className="list-choice">
            <label htmlFor={`${id}-status`}>Status</label>
            <select
              id={`${id}-status`}
              value={status}
              onChange={(event) => setStatus(event.target.value)}
            >
              <option value="">All</option>
              {statuses.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                </option>
              ))}
            </select>
          </span>
          <span className="list-choice">
            <label htmlFor={`${id}-sort`}>Sort</label>
            <select
              id={`${id}-sort`}
              value={sort}
              onChange={(event) => setSort(event.target.value)}
            >
              <option value="">Suggested order</option>
              {sorts.map((s) => (
                <option key={s.key} value={s.key}>
                  {s.label}
                </option>
              ))}
            </select>
          </span>
          <span className="muted" role="status">
            {shown.length === rows.length ? "" : `${shown.length} of ${rows.length} ${noun}`}
          </span>
        </div>
      )}
      {shown.length === 0 ? (
        <p className="muted">No {noun} match. Clear the search or choose another status.</p>
      ) : (
        <div className="scroll">
          <table>
            {children}
            <tbody>{shown.map((row) => row.row)}</tbody>
          </table>
        </div>
      )}
    </>
  );
}
