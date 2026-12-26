import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Refresh } from "@/components/refresh";
import { preloadShell, Shell } from "@/components/shell";
import {
  type AccountRights,
  api,
  type ArticleChecks,
  type ArticleDraft,
  type ArticleJob,
  type ArticleObservation,
  type BlogBrief,
  type BlogTopics,
  type Brand,
  type Catalog,
  type Fact,
  type GitHubStatus,
  type Usage,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";
import { CONNECTION_NOTICES } from "@/lib/connections";
import { lockFor } from "@/lib/locks";

import { BlogView } from "./view";

export const metadata: Metadata = { title: "Blog Writer · Kyro" };

const UUID = /^[0-9a-f-]{36}$/;
const value = <T,>(reply: { ok: true; data: T } | { ok: false } | null) =>
  reply && reply.ok ? reply.data : null;

/** S-9 Blog Writer (FR-5.1 to FR-5.6). The API decides every lock, check and number. */
export default async function BlogWriterPage({
  searchParams,
}: {
  searchParams: Promise<{ topic?: string; draft?: string; job?: string; notice?: string }>;
}) {
  preloadShell();
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  if (!brand) return <Shell current="blog">{null}</Shell>;
  const path = `/brands/${brand.id}`;
  const asked = await searchParams;
  const pick = (raw?: string) => (raw && UUID.test(raw) ? raw : undefined);
  const [rights, catalog, topics, usage] = await Promise.all([
    api<AccountRights>("GET", "/account/entitlements"),
    api<Catalog>("GET", "/plans"),
    api<BlogTopics>("GET", `${path}/blog/topics`),
    api<Usage>("GET", "/account/usage"),
  ]);
  const features = rights.ok ? rights.data.features : {};
  const plans = catalog.ok ? catalog.data.plans : [];
  const lock = rights.ok ? lockFor(plans, features, "blog_writer") : null;
  const topicList = value(topics)?.topics ?? [];
  const topicId = pick(asked.topic);
  const draftId =
    pick(asked.draft) ?? topicList.find((t) => t.task_id === topicId)?.draft_id ?? undefined;
  const jobId = pick(asked.job);
  const [brief, job, draft, checks, observed, github, facts] = await Promise.all([
    topicId && !draftId && !lock
      ? api<BlogBrief>("GET", `${path}/blog/topics/${topicId}/brief`)
      : null,
    jobId ? api<ArticleJob>("GET", `${path}/blog/jobs/${jobId}`) : null,
    draftId && !lock ? api<ArticleDraft>("GET", `${path}/blog/drafts/${draftId}`) : null,
    draftId && !lock ? api<ArticleChecks>("GET", `${path}/blog/drafts/${draftId}/checks`) : null,
    draftId ? api<ArticleObservation>("GET", `${path}/blog/drafts/${draftId}/measure`) : null,
    lock ? null : api<GitHubStatus>("GET", `${path}/github`),
    lock ? null : api<Fact[]>("GET", `${path}/evidence`),
  ]);
  const running = value(job);
  if (running?.status === "succeeded" && running.draft_id && !draftId)
    redirect(`/blog-writer?draft=${running.draft_id}#create-card`);
  const working = running && (running.status === "queued" || running.status === "running");
  return (
    <Shell brand={brand} current="blog">
      {working && <Refresh seconds={5} />}
      <BlogView
        brand={brand}
        topics={topics.ok ? topics.data : "error"}
        topicId={topicId ?? null}
        brief={value(brief)}
        job={running}
        draft={value(draft)}
        checks={value(checks)}
        observed={value(observed)}
        github={value(github)}
        facts={value(facts)}
        connection={(asked.notice && CONNECTION_NOTICES[asked.notice]) || null}
        lock={lock}
        credits={
          usage.ok && catalog.ok
            ? {
                left: usage.data.credits.left,
                article: catalog.data.credit_costs.article ?? 0,
                metadata: catalog.data.credit_costs.suggest_metadata ?? 0,
              }
            : null
        }
        exportLock={rights.ok ? lockFor(plans, features, "export") : null}
        pullLock={rights.ok ? lockFor(plans, features, "article_pull_request") : null}
        notice={asked.notice ?? null}
      />
    </Shell>
  );
}
