import Link from "next/link";
import type { ReactNode } from "react";

import { Info } from "@/components/info";
import type { Brand, SiteReadiness } from "@/lib/api";
import { groups, NOT_CHECKED, passed, scored, type Verdict, verdict } from "@/lib/scan";
import { date } from "@/lib/words";

import { ScanAgain } from "./button";
import styles from "./scan.module.css";

const TAG: Record<Verdict, string> = {
  Pass: "tag success",
  Partly: "tag warning",
  "Needs fixing": "tag warning",
  "Not scored": "tag",
};

export function ScanView({
  brand,
  scanning,
  readiness,
}: {
  brand: Brand;
  scanning: boolean;
  readiness: SiteReadiness | "error" | null;
}) {
  return (
    <div className={styles.page}>
      <div className="row">
        <div>
          <h1>Website Scan</h1>
          <p className="muted">
            Readiness checks on the pages Kyro crawled
            {readiness && readiness !== "error" && ` · last scan ${date(readiness.computed_at)}`}
          </p>
        </div>
        <div className="push">
          <ScanAgain brand={brand.id} scanning={scanning} />
        </div>
      </div>
      {readiness === "error" ? (
        <p className="note error" role="alert">
          The scan could not be loaded. Try again in a minute.
        </p>
      ) : readiness === null ? (
        <section className="card">
          <h2>Not checked yet</h2>
          <p className="muted">
            {scanning
              ? "We are reading your site. The checks appear here when it is done."
              : "No scan of your site has finished yet."}
          </p>
        </section>
      ) : (
        <Checks readiness={readiness} excluded={brand.crawl?.excluded_paths.length ?? 0} />
      )}
    </div>
  );
}

function Checks({ readiness, excluded }: { readiness: SiteReadiness; excluded: number }) {
  const all = groups(readiness.checks);
  // Checks that carry no points are information only: the closing note names them.
  const eligibility = all.eligibility.filter((c) => c.max_points > 0);
  const content = all.content.filter((c) => c.max_points > 0);
  const unchecked = NOT_CHECKED.filter((c) => !eligibility.some((check) => check.id === c.id));
  return (
    <>
      <div className="cols-4">
        <section className="card">
          <p className="muted">Readiness</p>
          <p className="big">
            {passed(eligibility) + passed(content)}/{scored(eligibility) + scored(content)}
          </p>
        </section>
        <section className="card">
          <p className="muted">Eligibility</p>
          <p className="big">
            {passed(eligibility)}/{scored(eligibility)}
          </p>
        </section>
        <section className="card">
          <p className="muted">Content</p>
          <p className="big">
            {passed(content)}/{scored(content)}
          </p>
        </section>
        <section className="card">
          <p className="muted">Pages the crawler could read</p>
          <p className="big">
            {readiness.pages_read}
            {excluded > 0 && ` of ${readiness.pages_read + excluded}`}
          </p>
        </section>
      </div>
      <Group title="Eligibility: can AI engines reach and read your pages?" checks={eligibility}>
        {unchecked.length > 0 && (
          <p className="muted">Not checked yet: {unchecked.map((c) => c.name).join(", ")}.</p>
        )}
      </Group>
      <Group title="Content: can an assistant quote you?" checks={content} />
      <Info label="About these checks" text>
        llms.txt is informational only: no major AI platform has committed to using it. Eligibility
        is listed first because an unreachable page cannot be cited, whatever its wording.
      </Info>
    </>
  );
}

function Group({
  title,
  checks,
  children,
}: {
  title: string;
  checks: SiteReadiness["checks"];
  children?: ReactNode;
}) {
  return (
    <section className="card" aria-label={title}>
      <h2>{title}</h2>
      <div className="scroll compact">
        <table>
          <thead>
            <tr>
              <th scope="col">Check</th>
              <th scope="col">Result</th>
              <th scope="col">Action</th>
            </tr>
          </thead>
          <tbody>
            {checks.map((check) => {
              const result = verdict(check);
              return (
                <tr key={check.id}>
                  <td title={check.detail}>{check.label}</td>
                  <td>
                    <span className={TAG[result]}>{result}</span>
                  </td>
                  <td>
                    {(result === "Partly" || result === "Needs fixing") && (
                      <Link href="/improve" aria-label={`Fix in Improve Pages: ${check.label}`}>
                        Fix in Improve Pages
                      </Link>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {children}
    </section>
  );
}
