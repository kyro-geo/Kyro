import { LockedButton, MoreLocked } from "@/components/locks";
import { Info } from "@/components/info";
import type { OffsiteAllowance, Reviews } from "@/lib/api";
import type { Lock } from "@/lib/locks";

import { ReviewStatus } from "./forms";
import styles from "./offsite.module.css";
import { ReviewWorkspace } from "./review-workspace";
import { failed, HIDDEN, Section } from "./section";

export const REVIEW_STATUS: Record<string, string> = {
  open: "Not started",
  in_progress: "Requested",
  done: "Done",
  verified: "Verified",
};

/** FR-7.2: review platforms from cited review pages. Kyro never asks customers itself. */
export function ReviewsSection(props: {
  brand: string;
  hidden: boolean;
  reviews: Reviews | "error";
  allowance: OffsiteAllowance | null;
  draftLock: Lock | null;
  open?: string;
}) {
  const { reviews, hidden } = props;
  const head = {
    id: "reviews",
    title: "Reviews",
    sub: "Ask real customers on the platforms AI cites",
  };
  if (reviews === "error") return <Section {...head}>{failed}</Section>;
  const rows = reviews.rows;
  return (
    <Section {...head} badge={rows.filter((r) => r.current).length}>
      <Info label="How review requests work" text>
        AI engines often cite review pages when they recommend a business. Kyro shows which ones
        apply to you and drafts a message you can send to real customers asking for an honest
        review. Never offer anything in return.
      </Info>
      {rows.length === 0 ? (
        <p className="muted">
          {reviews.week === null
            ? hidden
              ? HIDDEN
              : "Not measured yet. Review platforms appear after the first AI answers."
            : `No review page is cited in the latest ${reviews.tracked_answers} answers.`}
        </p>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Platform</th>
                <th scope="col">Why it matters</th>
                <th scope="col">Your status</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.platform}>
                  <td>
                    <b>{r.name}</b>
                  </td>
                  <td>
                    {r.current ? `Cited in ${r.why.replace(/^cited in /, "")}` : "Not cited now"}
                  </td>
                  <td className={styles.status}>
                    {r.status === "verified" ? (
                      <span className="tag success">{REVIEW_STATUS[r.status]}</span>
                    ) : (
                      <ReviewStatus
                        key={r.status}
                        brand={props.brand}
                        platform={r.platform}
                        status={r.status}
                      />
                    )}
                  </td>
                  <td className={styles.actions}>
                    {!r.current ? null : props.draftLock ? (
                      <LockedButton lock={props.draftLock}>Draft request</LockedButton>
                    ) : (
                      <a
                        className="button"
                        href={`/offsite?review=${encodeURIComponent(r.platform)}#review`}
                        aria-label={`Draft request: ${r.name}`}
                      >
                        Draft request
                      </a>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {(() => {
        const open = rows.find((r) => r.current && r.platform === props.open);
        return open && !props.draftLock ? (
          <div id="review">
            <ReviewWorkspace
              key={open.platform}
              brand={props.brand}
              platform={open}
              allowance={props.allowance}
            />
          </div>
        ) : null;
      })()}
      <MoreLocked count={reviews.more_locked} one="review platform" many="review platforms" />
    </Section>
  );
}
