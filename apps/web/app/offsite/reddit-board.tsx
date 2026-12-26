"use client";

import { type ReactNode, useState } from "react";

import { LockedButton } from "@/components/locks";
import { StatusTag } from "@/components/tags";
import type { RedditPanel } from "@/lib/api";
import { ENGINE_NAMES } from "@/lib/competitors";
import type { Lock } from "@/lib/locks";

import { ThreadStatus } from "./forms";
import styles from "./offsite.module.css";

type Thread = RedditPanel["threads"][number];
const SORTS: { id: string; label: string; by: (a: Thread, b: Thread) => number }[] = [
  { id: "score", label: "Score", by: (a, b) => b.score - a.score },
  { id: "title", label: "Title", by: (a, b) => a.title.localeCompare(b.title) },
  {
    id: "subreddit",
    label: "Subreddit",
    by: (a, b) => (a.subreddit ?? "").localeCompare(b.subreddit ?? ""),
  },
];
const path = (url: string) => {
  try {
    return decodeURIComponent(new URL(url).pathname);
  } catch {
    return url;
  }
};

/** Communities on the left, their cited posts on the right (FR-7.3). It only filters and orders
 * the threads that the server sent. */
export function RedditBoard({
  threads,
  subreddits,
  rules,
  answers,
  brand,
  draftLock,
  open,
  note,
}: {
  /** The thread whose reply workspace is open. */
  open?: string;
  brand: string;
  threads: Thread[];
  subreddits: RedditPanel["subreddits"];
  rules: string[];
  /** How many tracked answers the counts are out of. */
  answers: number;
  draftLock: Lock | null;
  note: ReactNode;
}) {
  const [chosen, setChosen] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("score");
  const words = query.toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const shown = threads
    .filter((t) => chosen === null || t.subreddit === chosen)
    .filter((t) => {
      const text = `${t.title} ${t.subreddit ?? ""}`.toLocaleLowerCase();
      return words.every((word) => text.includes(word));
    })
    .sort((SORTS.find((s) => s.id === sort) ?? SORTS[0]!).by);
  const choices = [
    { name: null, label: "All", count: threads.length },
    ...subreddits.map((s) => ({
      name: s.name,
      label: s.name,
      count: threads.filter((t) => t.subreddit === s.name).length,
    })),
  ];
  return (
    <div className={styles.reddit}>
      <div>
        <h3>Subreddits cited ({subreddits.length})</h3>
        <div className={styles.communities} role="group" aria-label="Subreddits cited">
          {choices.map((c) => (
            <button
              key={c.label}
              type="button"
              className="button"
              aria-pressed={chosen === c.name}
              onClick={() => setChosen(c.name)}
            >
              {c.label} <span>{c.count}</span>
            </button>
          ))}
        </div>
      </div>
      <div className={styles.posts}>
        <h3>Posts cited ({shown.length})</h3>
        <div className="row">
          <input
            type="search"
            className={styles.search}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search title or subreddit…"
            aria-label="Search title or subreddit"
          />
          <span className="muted">Sort:</span>
          {SORTS.map((s) => (
            <button
              key={s.id}
              type="button"
              className="button"
              aria-pressed={sort === s.id}
              onClick={() => setSort(s.id)}
            >
              {s.label}
              {s.id === "score" && <span aria-hidden="true"> ▼</span>}
            </button>
          ))}
        </div>
        {shown.length === 0 ? (
          <p className="muted">No posts match. Clear the search or choose All.</p>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Title</th>
                  <th scope="col">Subreddit</th>
                  <th scope="col">Visibility score (out of 5)</th>
                  <th scope="col">Engines</th>
                  <th scope="col">Times cited</th>
                  <th scope="col">Brand in the AI answer</th>
                  <th scope="col">Status</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((t) => (
                  <tr key={t.key}>
                    <td className={styles.title}>
                      <a href={t.url} target="_blank" rel="noopener noreferrer nofollow">
                        {t.title}
                      </a>
                      <div className="muted">{path(t.url)}</div>
                    </td>
                    <td>{t.subreddit || "–"}</td>
                    <td title={rules.filter((_, i) => t.points[i]).join("; ") || "no rule met"}>
                      <div className={`bar ${styles.score}`} aria-hidden="true">
                        <span style={{ width: `${(t.score / 5) * 100}%` }} />
                      </div>
                      {t.score.toFixed(1)} / 5
                    </td>
                    <td>{t.engines.map((e) => ENGINE_NAMES[e] ?? e).join(", ")}</td>
                    <td>
                      {t.times_cited} of {answers}
                    </td>
                    <td>
                      <span className={`tag ${t.brand_mentioned ? "success" : "warning"}`}>
                        {t.brand_mentioned ? "Yes" : "No"}
                      </span>
                    </td>
                    <td>
                      <StatusTag status={t.status} />
                      {t.status === "done" && <div className="muted">No visible change yet</div>}
                      {t.comment_url && (
                        <div>
                          <a
                            href={t.comment_url}
                            target="_blank"
                            rel="noopener noreferrer nofollow"
                          >
                            Your comment
                          </a>
                        </div>
                      )}
                    </td>
                    <td>
                      {draftLock ? (
                        <LockedButton lock={draftLock}>Draft reply</LockedButton>
                      ) : (
                        <a
                          className="button"
                          href={`/offsite?thread=${encodeURIComponent(t.key)}#reply`}
                          aria-label={`Draft reply: ${t.title}`}
                        >
                          Draft reply
                        </a>
                      )}
                      {/* Marking a thread needs no draft. The open workspace has the same form. */}
                      {(draftLock !== null || t.key !== open) && (
                        <ThreadStatus brand={brand} thread={t.key} status={t.status} />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {note}
      </div>
    </div>
  );
}
