import { LockedButton, MoreLocked } from "@/components/locks";
import { Info } from "@/components/info";
import type { OffsiteAllowance, RedditPanel } from "@/lib/api";
import type { Lock } from "@/lib/locks";

import { RedditBoard } from "./reddit-board";
import { ReplyWorkspace } from "./reply";
import styles from "./offsite.module.css";
import { failed, HIDDEN, Section } from "./section";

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
  hidden: boolean;
  reddit: RedditPanel | "error";
  allowance: OffsiteAllowance | null;
  draftLock: Lock | null;
  /** The thread whose reply workspace is open, from the address. */
  open?: string;
}) {
  const { reddit, hidden } = props;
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
            ? hidden
              ? HIDDEN
              : "Not measured yet. Threads appear after the first AI answers."
            : "No Reddit threads cited for your prompts yet. Focus on the citation gaps below."}
        </p>
      </Section>
    );
  // The best place to start: the highest score that is still open.
  const best = [...reddit.threads].sort((a, b) => b.score - a.score);
  const first = best.find((t) => t.status === "open") ?? best[0]!;
  return (
    <Section {...head}>
      <RedditBoard
        threads={reddit.threads}
        subreddits={reddit.subreddits}
        rules={RULES}
        brand={props.brand}
        answers={reddit.tracked_answers}
        draftLock={props.draftLock}
        open={props.open}
        note={
          <Info label="How the score works" text>
            Score rule (hover a score): 1 point each for {RULES.join(", ")}. Votes, comments and
            thread age are not shown because Kyro can’t fetch them in this mode.
          </Info>
        }
      />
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
      <div className={`note error row ${styles.fix}`}>
        <span>
          Your Reddit presence can grow: track citations, spot trends, and draft replies with AI.
        </span>
        {props.draftLock ? (
          <LockedButton lock={props.draftLock}>Fix Reddit</LockedButton>
        ) : (
          <a
            className={`button push ${styles.fix_button}`}
            href={`/offsite?thread=${encodeURIComponent(first.key)}#reply`}
          >
            Fix Reddit
          </a>
        )}
      </div>
      <MoreLocked count={reddit.more_locked} one="cited thread" many="cited threads" />
    </Section>
  );
}
