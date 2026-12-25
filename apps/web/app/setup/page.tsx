import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { Refresh } from "@/components/refresh";
import {
  api,
  type AccountProfile,
  type Brand,
  type CrawlStatus,
  type QuestionList,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";
import { siteHint } from "@/lib/site-hint";
import { turnstileSiteKey } from "@/lib/turnstile";
import { countries, scanError } from "@/lib/words";

import { ProfileForm, QuestionsForm, ScanAgainForm, WebsiteForm } from "./forms";
import styles from "./setup.module.css";

export const metadata: Metadata = { title: "Setup · Kyro" };

const STEPS = ["Website", "Scan", "Questions", "Results"];

/** Every step is drawn from what is stored, so the setup continues after a reload (FR-2.1). */
export default async function SetupPage({ searchParams }: PageProps<"/setup">) {
  const { step, site, add } = await searchParams;
  const brands = await api<Brand[]>("GET", "/brands");
  if (!brands.ok)
    return (
      <Frame current={0}>
        <h1>Setup is not available</h1>
        <p className="note error" role="alert">
          {brands.problem.message}
        </p>
        <Link className="button" href="/setup">
          Try again
        </Link>
      </Frame>
    );
  // "+ Add brand" (FR-10.13): a new address, whatever brand is chosen. The server checks the plan.
  if (step === "website" && add === "1" && brands.data.length > 0)
    return (
      <Frame current={0}>
        <h1>Add a brand</h1>
        <p className="muted">
          Enter the client&apos;s website. Kyro reads its public pages and respects its robots.txt.
          The brand shares your plan&apos;s questions and credits.
        </p>
        <WebsiteForm back="/settings?tab=brands" {...await websiteChecks()} />
      </Frame>
    );
  const brand = await chooseBrand(brands.data);
  if (brand && brand.status !== "setup") redirect("/dashboard");

  if (!brand || step === "website")
    return (
      <Frame current={0}>
        <h1>Add your website</h1>
        <p className="muted">
          The address is all we need to start. Kyro reads up to 10 public pages and respects your
          robots.txt.
        </p>
        <WebsiteForm
          domain={brand?.domain}
          replaces={brand?.id}
          typed={brand ? undefined : siteHint(site)}
          {...await websiteChecks()}
        />
      </Frame>
    );

  const status = brand.crawl?.status;
  if (status === "queued" || status === "running")
    return (
      <Frame current={1}>
        <h1>Reading {brand.domain}</h1>
        <p className="muted" role="status">
          {status === "queued" ? "Waiting to start…" : "Reading pages and checking robots.txt…"}{" "}
          This usually takes a minute or two. You can close this page and come back.
        </p>
        <div className={styles.working} aria-hidden="true">
          <span />
        </div>
        <Refresh />
        <div className={`row ${styles.actions}`}>
          <Link className="button" href="/setup?step=website">
            ← Back
          </Link>
        </div>
      </Frame>
    );

  if (step === "questions" && brand.name && brand.category) {
    const list = await api<QuestionList>("GET", `/brands/${brand.id}/prompts`);
    return (
      <Frame current={2}>
        <h1>Questions your customers ask</h1>
        <p className="muted">
          Kyro suggests these from what you offer. Change them to sound like your customers. They
          work best without your name, so you can see whether an assistant names you unasked.
        </p>
        {list.ok ? (
          <QuestionsForm brand={brand.id} list={list.data} />
        ) : (
          <p className="note error" role="alert">
            {list.problem.message}
          </p>
        )}
      </Frame>
    );
  }

  const failed = status === "failed" || !brand.crawl;
  return (
    <Frame current={1}>
      <h1>{failed ? "Tell us about your business" : "Here’s what we found"}</h1>
      {failed ? (
        <>
          <p className="note">{scanError(brand.crawl?.error_code)}</p>
          <ScanAgainForm brand={brand.id} />
          <p className="muted">
            You can also go on without a scan. You will not get a readiness check.
          </p>
        </>
      ) : (
        brand.crawl && <ScanSummary crawl={brand.crawl} />
      )}
      <ProfileForm brand={brand} countries={countries} />
    </Frame>
  );
}

/** What the server asks for before it reads a new website: a person, and the accepted terms. */
async function websiteChecks() {
  const profile = await api<AccountProfile>("GET", "/account/profile");
  // A profile that could not be read: ask for both, because the server may need them.
  const human = !profile.ok || profile.data.needs_human_check;
  const siteKey = human ? turnstileSiteKey() : null;
  return {
    siteKey,
    closed: human && !siteKey,
    askTerms: !profile.ok || !profile.data.terms_accepted,
  };
}

function ScanSummary({ crawl }: { crawl: CrawlStatus }) {
  const skipped = Object.keys(crawl.skipped).length;
  const closed = crawl.excluded_paths.length;
  return (
    <>
      <p className="muted">
        Kyro read {crawl.pages_read} {crawl.pages_read === 1 ? "page" : "pages"} (your plan reads up
        to {crawl.page_limit}).
        {skipped > 0 && ` ${skipped} could not be read.`}
        {closed > 0 && ` ${closed} closed by robots.txt.`} Check the details and correct what is
        wrong.
      </p>
      {crawl.robots_reachable === false && (
        <p className="note">
          Your robots.txt file could not be read, so Kyro read only the home page. Assistants may
          hold back in the same way.
        </p>
      )}
    </>
  );
}

function Frame({ current, children }: { current: number; children: ReactNode }) {
  return (
    <main className={styles.page}>
      <p className={styles.title}>
        <span aria-hidden="true">K</span> Kyro setup
      </p>
      <ol className={styles.steps} aria-label="Setup steps">
        {STEPS.map((name, index) => (
          <li
            key={name}
            className={index < current ? styles.done : undefined}
            aria-current={index === current ? "step" : undefined}
          >
            <span aria-hidden="true">{index < current ? "✓" : index + 1}</span>
            {name}
          </li>
        ))}
      </ol>
      <section className="card">{children}</section>
    </main>
  );
}
