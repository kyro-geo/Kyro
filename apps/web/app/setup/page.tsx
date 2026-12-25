import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { CompetitorPicker } from "@/app/competitors/picker";
import { Refresh } from "@/components/refresh";
import {
  api,
  type AccountProfile,
  type AccountRights,
  type Brand,
  type BrandOverview,
  type CompetitorList,
  type CrawlStatus,
  type EngineScore,
  type QuestionList,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";
import { siteHint } from "@/lib/site-hint";
import { turnstileSiteKey } from "@/lib/turnstile";
import { countries, scanError } from "@/lib/words";

import { AskAgain } from "./ask-again";
import { FinishForm, ProfileForm, QuestionsForm, ScanAgainForm, WebsiteForm } from "./forms";
import styles from "./setup.module.css";

export const metadata: Metadata = { title: "Setup · Kyro" };

const STEPS = ["Website", "Scan", "Questions", "Analysis", "Competitors", "Complete"];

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
  if (step === "website" && add === "1" && brands.data.length > 0) {
    const overview = await api<BrandOverview>("GET", "/account/brands");
    const slots = overview.ok ? overview.data.brand_slots : null;
    return (
      <Frame
        current={0}
        title={slots?.limit ? `Add a brand · ${slots.used + 1} of ${slots.limit}` : "Add a brand"}
      >
        <h1>Add a brand</h1>
        <p className="muted">
          Enter the client&apos;s website. Kyro reads its public pages and respects its robots.txt.
          The brand shares your plan&apos;s questions and credits.
        </p>
        <WebsiteForm back="/settings?tab=brands" countries={countries} {...await websiteChecks()} />
      </Frame>
    );
  }
  const brand = await chooseBrand(brands.data);
  if (brand && brand.status !== "setup") {
    if (brand.setup_finished) redirect("/dashboard");
    return <AfterMeasuring brand={brand} step={typeof step === "string" ? step : undefined} />;
  }

  if (!brand || step === "website")
    return (
      <Frame current={0}>
        <h1>Add your website</h1>
        <p className="muted">
          The address is all we need to start. Kyro reads up to 10 public pages and respects your
          robots.txt.
        </p>
        <WebsiteForm
          brand={brand}
          countries={countries}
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
        <h1>Review questions</h1>
        <p className="muted">
          These are questions your customers might ask AI. Kyro chose a recommended set. They work
          best without your name, so you can see whether an assistant names you unasked.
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

/** The steps after the first measurement has started (FR-2.14). Nothing is asked again on "Back". */
async function AfterMeasuring({ brand, step }: { brand: Brand; step?: string }) {
  if (step === "questions") {
    const list = await api<QuestionList>("GET", `/brands/${brand.id}/prompts`);
    return (
      <Frame current={2}>
        <h1>Your questions</h1>
        <p className="muted">
          These have been asked, so they can&apos;t be changed here. The results belong to them.
        </p>
        {list.ok ? (
          <ul>
            {list.data.questions.map((question) => (
              <li key={question.id}>{question.text}</li>
            ))}
          </ul>
        ) : (
          <Failed message={list.problem.message} />
        )}
        <Buttons next={{ href: "/setup", label: "Back to the analysis" }} />
      </Frame>
    );
  }
  if (step === "competitors") return <Competitors brand={brand} />;
  const scores = await api<EngineScore[]>("GET", `/brands/${brand.id}/scores`);
  const engines = scores.ok ? scores.data : [];
  const working = engines.some(({ progress }) => progress.waiting > progress.lost);
  if (step === "complete") {
    const answers = engines.reduce((sum, { progress }) => sum + progress.answered, 0);
    return (
      <Frame current={5}>
        <h1>You’re all set</h1>
        <p className="note info">
          {answers} {answers === 1 ? "answer" : "answers"} from{" "}
          {engines.map((engine) => engine.engine_name).join(", ") || "no engine"} so far. The
          dashboard shows your score as soon as the answers are read. Connect GA4 and Search Console
          from the dashboard when you are ready.
        </p>
        <FinishForm brand={brand.id} />
      </Frame>
    );
  }
  const missing = engines.some(({ progress: p }) => p.lost + p.failed + p.unread > 0);
  return (
    <Frame current={3}>
      <h1>Analysis</h1>
      <p className="muted">
        Asking your questions with web search on. You can leave this page: the work goes on, and
        setup continues here when you come back.
      </p>
      {!scores.ok ? (
        <Failed message={scores.problem.message} />
      ) : (
        <ul className={styles.stages} role="status">
          <Stage name="Website read and details checked" done />
          {engines.map(({ engine, engine_name, progress }) => {
            const finished = progress.questions - progress.waiting;
            return (
              <Stage
                key={engine}
                name={`${engine_name} answers`}
                detail={`${finished} of ${progress.questions} questions finished`}
                done={progress.waiting <= progress.lost}
              />
            );
          })}
        </ul>
      )}
      {working ? (
        <Refresh />
      ) : (
        missing && (
          <>
            <p className="note">Some questions have no result. They do not count in your score.</p>
            <AskAgain brand={brand.id} label="Ask the missing questions again" setup />
          </>
        )
      )}
      <Buttons
        back="/setup?step=questions"
        next={
          working
            ? { href: "/dashboard", label: "Leave for now" }
            : { href: "/setup?step=competitors", label: "Review competitors" }
        }
      />
    </Frame>
  );
}

async function Competitors({ brand }: { brand: Brand }) {
  const [list, rights] = await Promise.all([
    api<CompetitorList>("GET", `/brands/${brand.id}/competitors`),
    api<AccountRights>("GET", "/account/entitlements"),
  ]);
  return (
    <Frame current={4}>
      <h1>Competitors</h1>
      <p className="muted">
        Brands that AI named in the answers. Accept the ones that really compete with you.{" "}
        {list.ok &&
          (list.data.limit === 0
            ? "Competitor tracking starts on Starter. Kyro keeps these suggestions for later."
            : list.data.limit !== null &&
              `Your plan tracks up to ${list.data.limit} ${list.data.limit === 1 ? "competitor" : "competitors"}.`)}
      </p>
      {list.ok ? (
        <CompetitorPicker
          brand={brand.id}
          competitors={list.data}
          planName={rights.ok ? rights.data.plan.name : "your plan"}
          known={brand.known_competitors}
        />
      ) : (
        <Failed message={list.problem.message} />
      )}
      <Buttons back="/setup" next={{ href: "/setup?step=complete", label: "Continue" }} />
    </Frame>
  );
}

const Failed = ({ message }: { message: string }) => (
  <p className="note error" role="alert">
    {message}
  </p>
);

function Stage({ name, detail, done }: { name: string; detail?: string; done: boolean }) {
  return (
    <li>
      <span aria-hidden="true">{done ? "✓" : "…"}</span> {name}{" "}
      <span className="muted">{detail ?? "done"}</span>
    </li>
  );
}

function Buttons({ back, next }: { back?: string; next: { href: string; label: string } }) {
  return (
    <div className={`row ${styles.actions}`}>
      {back && (
        <Link className="button" href={back}>
          ← Back
        </Link>
      )}
      <Link className="button primary push" href={next.href}>
        {next.label}
      </Link>
    </div>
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

function Frame({
  current,
  title = "Kyro setup",
  children,
}: {
  current: number;
  title?: string;
  children: ReactNode;
}) {
  return (
    <main className={styles.page}>
      <p className={styles.title}>
        <span aria-hidden="true">K</span> {title}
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
