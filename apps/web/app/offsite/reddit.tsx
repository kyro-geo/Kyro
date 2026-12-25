import { LockedButton } from "@/components/locks";
import { ListTable } from "@/components/list-table";
import { StatusTag } from "@/components/tags";
import type { OffsiteAllowance, RedditPanel } from "@/lib/api";
import { ENGINE_NAMES } from "@/lib/competitors";
import type { Lock } from "@/lib/locks";

import { ThreadStatus } from "./forms";
import { ReplyWorkspace } from "./reply";
import styles from "./offsite.module.css";
import { failed, Section } from "./section";

const RULES = [
  "cited in the last 7 days",
  "cited by 2 or more engines",
  "cited in 3 or more answers",
  "cited in 10% or more of the tracked answers",
  "cited in two weekly snapshots in a row",
];

/** FR-7.3, FR-7.7, Algorithm 11: threads from stored citations only. Kyro never opens Reddit. */
export function RedditSection(props: {
  brand: string;
  reddit: RedditPanel | "error";
  allowance: OffsiteAllowance | null;
  draftLock: Lock | null;
  /** The thread whose reply workspace is open, from the address. */
  open?: string;
}) {
  const { reddit } = props;
  const head = {
    id: "reddit",
    title: "Reddit",
    sub: "Threads AI already cites for your prompts",
  };
  if (reddit === "error") return <Section {...head}>{failed}</Section>;
  if (reddit.threads.length === 0)
    return (
      <Section {...head} badge={0}>
        <p className="muted">
          {reddit.week === null
            ? "Not measured yet. Threads appear after the first AI answers."
            : "No Reddit threads cited for your prompts yet. Focus on the citation gaps below."}
        </p>
      </Section>
    );
  return (
    <Section {...head} badge={reddit.threads.length}>
      <p className="muted">
        Communities AI cites:{" "}
        {reddit.subreddits.map((s) => `${s.name} (${s.citations})`).join(", ") || "none named"}
      </p>
      <ListTable
        noun="threads"
        sorts={[
          { key: "score", label: "Visibility score", descending: true },
          { key: "title", label: "Title, A to Z" },
          { key: "subreddit", label: "Subreddit, A to Z" },
        ]}
        rows={reddit.threads.map((t) => ({
          id: t.key,
          text: `${t.title} ${t.subreddit ?? ""}`,
          status: t.status,
          sort: { score: t.score, title: t.title, subreddit: t.subreddit ?? "" },
          row: (
            <tr key={t.key}>
              <td>
                <a href={t.url} target="_blank" rel="noopener noreferrer nofollow">
                  {t.title}
                </a>
                <div className="muted">{t.questions[0] ?? ""}</div>
              </td>
              <td>{t.subreddit || "–"}</td>
              <td>
                <div className={`bar ${styles.score}`} aria-hidden="true">
                  <span style={{ width: `${(t.score / 5) * 100}%` }} />
                </div>
                <b>{t.score} / 5</b>
                <div className="muted">
                  {RULES.filter((_, i) => t.points[i]).join("; ") || "no rule met"}
                </div>
              </td>
              <td>{t.engines.map((e) => ENGINE_NAMES[e] ?? e).join(", ")}</td>
              <td>{t.evidence}</td>
              <td>
                <span className={`tag ${t.brand_mentioned ? "success" : "warning"}`}>
                  {t.brand_mentioned ? "Yes" : "No"}
                </span>
              </td>
              <td>
                <StatusTag status={t.status} />
                {t.comment_url && (
                  <div>
                    <a href={t.comment_url} target="_blank" rel="noopener noreferrer nofollow">
                      Your comment
                    </a>
                  </div>
                )}
              </td>
              <td className={styles.actions}>
                {props.draftLock ? (
                  <LockedButton lock={props.draftLock}>Draft reply</LockedButton>
                ) : (
                  <a
                    className="button"
                    href={`/offsite?thread=${encodeURIComponent(t.key)}#reply`}
                    aria-label={`Draft reply: ${t.title}`}
                  >
                    Draft reply
                  </a>
                )}
                <ThreadStatus brand={props.brand} thread={t.key} status={t.status} />
              </td>
            </tr>
          ),
        }))}
      >
        <thead>
          <tr>
            <th scope="col">Thread</th>
            <th scope="col">Subreddit</th>
            <th scope="col">Visibility score (out of 5)</th>
            <th scope="col">Engines</th>
            <th scope="col">Times cited</th>
            <th scope="col">Brand in the AI answer</th>
            <th scope="col">Status</th>
            <th scope="col">Action</th>
          </tr>
        </thead>
      </ListTable>
      {(() => {
        const open = reddit.threads.find((t) => t.key === props.open);
        return open && !props.draftLock ? (
          <div id="reply">
            <ReplyWorkspace
              key={open.key}
              brand={props.brand}
              thread={open}
              allowance={props.allowance}
            />
          </div>
        ) : null;
      })()}
      <p className="muted">
        Score rule: 1 point each for {RULES.join(", ")}. Votes, comments and thread age are not
        shown because Kyro reads Reddit only through the citations in its own AI answers.
      </p>
    </Section>
  );
}
