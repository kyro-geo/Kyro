import Link from "next/link";
import { LockedButton } from "@/components/locks";
import { ListTable } from "@/components/list-table";
import { PRIORITY_ORDER, StatusTag } from "@/components/tags";
import type {
  Brand,
  CitationGaps,
  OffsiteAllowance,
  RedditPanel,
  Reviews,
  OffsiteSummary,
  OffsiteChanges,
} from "@/lib/api";
import { ENGINE_NAMES } from "@/lib/competitors";
import type { Lock } from "@/lib/locks";

import { CollapseAll, GapStatus, Refresh } from "./forms";
import styles from "./offsite.module.css";
import { ChangesSection, SummaryStrip } from "./progress";
import { RedditSection } from "./reddit";
import { ReviewsSection } from "./reviews";
import { failed, Section } from "./section";
import { ListingWorkspace } from "./workspace";
import { Icon } from "@/components/icon";

type Loaded<T> = T | "error";
export type OffsiteProps = {
  brand: Brand;
  gaps: Loaded<CitationGaps>;
  allowance: Loaded<OffsiteAllowance>;
  reddit: Loaded<RedditPanel>;
  reviews: Loaded<Reviews>;
  summary: Loaded<OffsiteSummary>;
  changes: Loaded<OffsiteChanges>;
  /** The review platform whose request workspace is open, from the address. */
  review?: string;
  /** The gap whose workspace is open, from the address. */
  open?: string;
  /** The Reddit thread whose reply workspace is open, from the address. */
  thread?: string;
  /** Drafting is not on this plan (Free): the plan that has it. */
  draftLock: Lock | null;
};

const KIND: Record<string, string> = {
  directory: "Directory",
  review: "Review site",
  media: "Media",
  video: "Video",
};
const PRIORITY: Record<string, string> = { high: "High", medium: "Medium", low: "Low" };
const day = (iso: string | null | undefined) =>
  iso
    ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })
    : null;
const engines = (ids: string[]) => ids.map((e) => ENGINE_NAMES[e] ?? e).join(", ");

/** S-11 Off-Site (FR-7.1 to FR-7.9). Built only from citations in Kyro's stored answers. */
export function OffsiteView(props: OffsiteProps) {
  const { gaps, allowance } = props;
  const asOf = gaps !== "error" ? day(gaps.data_as_of) : null;
  return (
    <div className={styles.page}>
      {allowance !== "error" && allowance.drafts_limit !== null && !props.draftLock && (
        <p className="note info">
          Off-Site drafts this month: {allowance.drafts_used} of {allowance.drafts_limit}. Drafts
          use no credits.
        </p>
      )}
      <div className="row">
        <div>
          <h1>Off-Site</h1>
          <p className="muted">
            Based on sources AI cited in the latest probes ·{" "}
            {asOf ? `data as of ${asOf}` : "not measured yet"} · citation-only mode
          </p>
        </div>
        <div className="push row">
          <Refresh />
          <CollapseAll />
        </div>
      </div>
      <section className="card" aria-labelledby="tracked">
        <h2 id="tracked">How Off-Site results are tracked</h2>
        <p className="muted">
          Kyro never submits, posts or sends anything for you. It tracks each action as before and
          after only, since similar sources cannot be held out, and labels the result as an
          experiment and weaker evidence.
        </p>
      </section>
      <SummaryStrip summary={props.summary} />
      <RedditSection
        brand={props.brand.id}
        reddit={props.reddit}
        allowance={props.allowance === "error" ? null : props.allowance}
        draftLock={props.draftLock}
        open={props.thread}
      />
      <GapsSection {...props} />
      <ReviewsSection
        brand={props.brand.id}
        reviews={props.reviews}
        allowance={props.allowance === "error" ? null : props.allowance}
        draftLock={props.draftLock}
        open={props.review}
      />
      <ChangesSection changes={props.changes} />
    </div>
  );
}

function GapsSection({ brand, gaps, open: chosen, draftLock, allowance }: OffsiteProps) {
  const head = {
    id: "gaps",
    title: "Citation gaps",
    sub: "Sources AI cites for competitors but not for you",
  };
  if (gaps === "error") return <Section {...head}>{failed}</Section>;
  const open = gaps.rows.filter((r) => r.current && r.status === "open").length;
  if (gaps.week === null)
    return (
      <Section {...head} badge={0}>
        <p className="muted">Not measured yet. Citation gaps appear after the first AI answers.</p>
      </Section>
    );
  return (
    <Section {...head} badge={open}>
      {gaps.rows.length === 0 ? (
        <p className="muted">
          No citation gaps in the latest {gaps.tracked_answers} answers: no directory, review site,
          media or video page is cited for another business and not for you.
        </p>
      ) : (
        <ListTable
          noun="sources"
          sorts={[
            { key: "title", label: "Source, A to Z" },
            { key: "priority", label: "Priority, high first" },
            { key: "answers", label: "Most answers", descending: true },
          ]}
          rows={gaps.rows.map((g) => ({
            id: g.source,
            text: `${g.example_title ?? ""} ${g.source} ${g.cited_for.join(" ")}`,
            status: g.status,
            sort: {
              title: g.example_title ?? g.source,
              priority: g.current ? (PRIORITY_ORDER[g.priority] ?? 3) : 4,
              answers: g.current ? g.prompts_affected : 0,
            },
            row: (
              <tr key={g.source}>
                <td>
                  <b>{g.example_title ?? g.source}</b>
                  <div className="muted">{g.source}</div>
                </td>
                <td>{g.kind ? KIND[g.kind] : "–"}</td>
                <td>{g.cited_for.join(", ") || "–"}</td>
                <td>
                  {g.current
                    ? `${g.prompts_affected} of ${gaps.tracked_answers} answers`
                    : "Not a gap this week"}
                </td>
                <td>{engines(g.engines) || "–"}</td>
                <td>{g.current ? PRIORITY[g.priority] : "–"}</td>
                <td>
                  <StatusTag status={g.status} />
                  {g.status === "done" && <div className="muted">No visible change yet</div>}
                </td>
                <td className={styles.actions}>
                  {!g.current ? (
                    <GapStatus brand={brand.id} source={g.source} status={g.status} />
                  ) : draftLock ? (
                    <LockedButton lock={draftLock}>Get listed</LockedButton>
                  ) : (
                    <a
                      className="button"
                      href={`/offsite?gap=${encodeURIComponent(g.source)}#workspace`}
                      aria-label={`${g.status === "open" ? "Get listed" : "Continue"}: ${g.source}`}
                    >
                      {g.status === "open" ? "Get listed" : "Continue"}
                    </a>
                  )}
                </td>
              </tr>
            ),
          }))}
        >
          <thead>
            <tr>
              <th scope="col">Source</th>
              <th scope="col">Type</th>
              <th scope="col">Cited for</th>
              <th scope="col">Prompts affected</th>
              <th scope="col">Engines</th>
              <th scope="col">Priority</th>
              <th scope="col">Status</th>
              <th scope="col">Action</th>
            </tr>
          </thead>
        </ListTable>
      )}
      {(() => {
        const gap = gaps.rows.find((r) => r.current && r.source === chosen);
        return gap && !draftLock ? (
          <div id="workspace">
            <ListingWorkspace
              key={gap.source}
              brand={brand.id}
              gap={gap}
              allowance={allowance === "error" ? null : allowance}
            />
          </div>
        ) : null;
      })()}
      {gaps.more_locked > 0 && (
        <p className="note info">
          <Icon name="lock" size={15} /> {gaps.more_locked} more citation{" "}
          {gaps.more_locked === 1 ? "gap" : "gaps"} and drafting start on a paid plan.{" "}
          <Link href="/settings?tab=billing">See plans</Link>
        </p>
      )}
    </Section>
  );
}
