import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Refresh } from "@/components/refresh";
import { preloadShell, Shell } from "@/components/shell";
import {
  type AccountRights,
  api,
  type Brand,
  type Catalog,
  type ChangeMeasure,
  type ChangeSet,
  type Diagnostics,
  type Fact,
  type GitHubStatus,
  type OptJob,
  type OptTask,
  type PageStructure,
  type Usage,
  preload,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";
import { lockFor } from "@/lib/locks";

import { ImproveView } from "./view";

export const metadata: Metadata = { title: "Improve Pages · Kyro" };

const UUID = /^[0-9a-f-]{36}$/;
const value = <T,>(reply: { ok: true; data: T } | { ok: false }) => (reply.ok ? reply.data : null);

/** S-8 Improve Pages (FR-4.1 to FR-4.13). The API decides every lock, verdict and number. */
export default async function ImprovePage({
  searchParams,
}: {
  searchParams: Promise<{ task?: string; notice?: string }>;
}) {
  preloadShell();
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  if (!brand) return <Shell current="improve">{null}</Shell>;
  const path = `/brands/${brand.id}`;
  preload(`${path}/github`, `${path}/evidence`, "/account/usage");
  const [rights, catalog, diagnostics, tasks] = await Promise.all([
    api<AccountRights>("GET", "/account/entitlements"),
    api<Catalog>("GET", "/plans"),
    api<Diagnostics>("GET", `${path}/diagnostics`),
    api<OptTask[]>("GET", `${path}/opt-tasks`),
  ]);
  const features = rights.ok ? rights.data.features : {};
  const plans = catalog.ok ? catalog.data.plans : [];
  const asked = (await searchParams).task;
  const list = (value(tasks) ?? []).filter((t) => t.module === "improve_pages");
  const task =
    list.find((t) => t.id === asked) ??
    (asked && UUID.test(asked)
      ? undefined
      : (list.find((t) => t.status === "in_progress") ?? list[0]));
  const [job, change, measure, github, structure, evidence, usage] = await Promise.all([
    task?.job_id ? api<OptJob>("GET", `${path}/opt-jobs/${task.job_id}`) : null,
    task?.change_set_id ? api<ChangeSet>("GET", `${path}/change-sets/${task.change_set_id}`) : null,
    task?.change_set_id
      ? api<ChangeMeasure>("GET", `${path}/change-sets/${task.change_set_id}/measure`)
      : null,
    api<GitHubStatus>("GET", `${path}/github`),
    task?.page_id ? api<PageStructure>("GET", `${path}/pages/${task.page_id}/structure`) : null,
    api<Fact[]>("GET", `${path}/evidence`),
    api<Usage>("GET", "/account/usage"),
  ]);
  const working = job?.ok && (job.data.status === "queued" || job.data.status === "running");
  return (
    <Shell brand={brand} current="improve">
      {working && <Refresh seconds={5} />}
      <ImproveView
        opened={(await searchParams).notice === "opened"}
        brand={brand}
        diagnostics={diagnostics.ok ? diagnostics.data : "error"}
        tasks={tasks.ok ? list : "error"}
        task={task ?? null}
        job={job ? value(job) : null}
        change={change ? value(change) : null}
        measure={measure ? value(measure) : null}
        github={value(github)}
        fixLock={rights.ok ? lockFor(plans, features, "improve_fixes") : null}
        exportLock={rights.ok ? lockFor(plans, features, "export") : null}
        structure={structure ? value(structure) : null}
        evidence={value(evidence)}
        creditsLeft={usage.ok ? usage.data.credits.left : null}
      />
    </Shell>
  );
}
