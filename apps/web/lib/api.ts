import "server-only";

import type { components, paths } from "@kyro/shared";
import { redirect } from "next/navigation";
import { cache } from "react";

import saved from "@/lib/public-config.json";
import { accessToken } from "@/lib/session";

type Schemas = components["schemas"];
export type AccountActivity = Schemas["AccountActivity"];
export type AccountProfile = Schemas["AccountProfile"];
export type Notifications = Schemas["Notifications"];
export type AccountRights = Schemas["AccountRights"];
export type AccountSecurity = Schemas["AccountSecurity"];
export type AccountSession = Schemas["AccountSession"];
export type Catalog = Schemas["Catalog"];
export type Method = Schemas["Method"];
export type Brand = Schemas["Brand"];
export type BrandOverview = Schemas["BrandOverview"];
export type CrawlStatus = Schemas["CrawlStatus"];
export type EngineScore = Schemas["EngineScore"];
export type Problem = Schemas["Problem"];
export type Profile = Schemas["Profile"];
export type QuestionList = Schemas["QuestionList"];
export type Result = Schemas["Result"];
export type SpotCheck = Schemas["SpotCheck"];
export type AccuracyClaim = Schemas["AccuracyClaim"];
export type Usage = Schemas["Usage"];
export type Billing = Schemas["Billing"];
export type CompetitorList = Schemas["CompetitorList"];
export type ShareOfVoice = Schemas["ShareOfVoice"];
export type WhereTheyWin = Schemas["WhereTheyWin"];
export type TopicGaps = Schemas["TopicGaps"];
export type CitationGaps = Schemas["CitationGaps"];
export type OffsiteDraft = Schemas["OffsiteDraft"];
export type OffsiteAllowance = Schemas["DraftAllowance"];
export type RedditPanel = Schemas["RedditPanel"];
export type Reviews = Schemas["Reviews"];
export type OffsiteSummary = Schemas["OffsiteSummary"];
export type OffsiteChanges = Schemas["WeeklyChanges"];
export type GoogleStatus = Schemas["GoogleStatus"];
export type GoogleSummary = Schemas["GoogleSummary"];
export type GoogleChoices = Schemas["GoogleChoices"];
export type GoogleConnection = Schemas["GoogleConnection"];
export type Question = Schemas["Question"];
export type SiteReadiness = Schemas["SiteReadiness"];
export type Diagnostics = Schemas["Diagnostics"];
export type OptTask = Schemas["Task"];
export type OptJob = Schemas["Job"];
export type OptEdit = Schemas["EditOut"];
export type TestedQuery = Schemas["Tested"];
export type Fact = Schemas["Fact"];
export type JsonLd = Schemas["JsonLdOut"];
export type ChangeSet = Schemas["ChangeSet"];
export type ChangeMeasure = Schemas["Measure"];
export type ChangeResults = Schemas["ChangeResults"];
export type TrackedChange = Schemas["TrackedChange"];
export type GitHubStatus = Schemas["GitHubStatus"];
export type PageStructure = Schemas["StructureOut"];
export type BlogTopics = Schemas["Topics"];
export type BlogTopic = Schemas["Topic"];
export type BlogBrief = Schemas["Brief"];
export type ArticleJob = Schemas["ArticleJob"];
export type ArticleDraft = Schemas["Draft"];
export type ArticleChecks = Schemas["Checks"];
export type ArticleCopy = Schemas["Copy"];
export type ArticleObservation = Schemas["Observation"];
export type PagePatterns = Schemas["Patterns"];
export type PagePattern = Schemas["PatternRow"];
export type PageTemplate = Schemas["Template"];
export type PageTemplateBody = Schemas["Body"];
export type PageBatch = Schemas["Batch"];
export type PagesJob = Schemas["PagesJob"];
export type PagePreview = Schemas["Preview"];
export type PatternObservation = Schemas["PatternObservation"];
export type ArticleLive = Schemas["Live"];
export type Admin = Schemas["Admin"];
export type AdminUsers = Schemas["AdminUsers"];
export type AdminSpend = Schemas["Spend"];
export type ProviderHealth = Schemas["ProviderHealth"];
export type FailedJob = Schemas["FailedJob"];
export type OpsAlert = Schemas["Alert"];
export type Flag = Schemas["Flag"];
export type AuditEntry = Schemas["AuditEntry"];
export type AssistantReply = Schemas["AssistantReply"];
export type AssistantState = Schemas["AssistantState"];
export type SupportTicket = Schemas["SupportTicket"];
export type Ticket = Schemas["Ticket"];
export type Readiness = paths["/api/ready"]["get"]["responses"][200]["content"]["application/json"];

const TIMEOUT_MS = 10_000;
const base = () => process.env.API_URL ?? "http://localhost:8000";

/** Export my data (API-40, BR-17): the API's JSON file, passed through as a download. */
export async function exportAccount(): Promise<Response> {
  const token = await accessToken();
  if (!token) redirect("/login");
  const failed = () =>
    Response.redirect(new URL("/settings?tab=security&notice=failed", siteUrl()), 303);
  let response: Response;
  try {
    response = await fetch(`${base()}/api/account/export`, {
      cache: "no-store",
      headers: { Authorization: `Bearer ${token}` },
      signal: AbortSignal.timeout(60_000),
    });
  } catch {
    return failed();
  }
  // Outside the try: redirect() works by throwing.
  if (response.status === 401) redirect("/login?notice=ended");
  if (!response.ok) return failed();
  return new Response(response.body, {
    headers: {
      "Content-Type": "application/json",
      "Content-Disposition":
        response.headers.get("content-disposition") ?? 'attachment; filename="kyro-export.json"',
      "Cache-Control": "no-store",
    },
  });
}

const siteUrl = () => process.env.SITE_URL || "http://localhost:3000";

/** Reads the API's readiness. Returns null when the API cannot be reached or answers nonsense. */
export async function getReadiness(): Promise<Readiness | null> {
  try {
    const response = await fetch(`${base()}/api/ready`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    // 503 also carries a readiness body: it says which service is down.
    if (!response.ok && response.status !== 503) return null;
    return (await response.json()) as Readiness;
  } catch {
    return null;
  }
}

async function publicGet<T>(path: string): Promise<T | null> {
  try {
    const response = await fetch(`${base()}/api${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    return response.ok ? ((await response.json()) as T) : null;
  } catch {
    return null;
  }
}

/**
 * The plans configuration for the public site (FR-9.4). When the API cannot be reached, the copy in
 * public-config.json is shown: supabase/tests/test_public_config.py writes it from the migrations
 * and fails when it differs from them, so it is never typed by hand (D-132).
 */
export const publicCatalog = async (): Promise<Catalog> =>
  (await publicGet<Catalog>("/plans")) ?? (saved.catalog as Catalog);

/** The scoring method's weights and limits, for Documentation (FR-9.5), with the same copy. */
export const publicMethod = async (): Promise<Method> =>
  (await publicGet<Method>("/method")) ?? saved.method;

export type UnsubscribeResult = "weekly_email" | "all" | "invalid" | "failed";

/**
 * One-click unsubscribe (FR-8.2, RFC 8058, D-083). The signed token is the only proof needed: no
 * sign-in, so the link works from any mail app. Never logs the token.
 */
export async function unsubscribe(token: string): Promise<UnsubscribeResult> {
  try {
    const response = await fetch(`${base()}/api/email/unsubscribe`, {
      method: "POST",
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (response.status === 400 || response.status === 422) return "invalid";
    if (!response.ok) return "failed";
    const { scope } = (await response.json()) as { scope: "weekly_email" | "all" };
    return scope;
  } catch {
    return "failed";
  }
}

/**
 * A file from the API (an export), passed through with its own headers. The browser cannot send the
 * access token itself, so downloads go through the web server.
 */
export async function download(path: string): Promise<Response> {
  const token = await accessToken();
  if (!token) return new Response("Sign in first.", { status: 401 });
  try {
    const answer = await fetch(`${base()}/api${path}`, {
      cache: "no-store",
      headers: { Authorization: `Bearer ${token}` },
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (answer.status === 403) return Response.redirect(new URL("/dashboard", siteUrl()), 303);
    const headers = new Headers({ "X-Content-Type-Options": "nosniff" });
    for (const name of ["Content-Type", "Content-Disposition"]) {
      const value = answer.headers.get(name);
      if (value) headers.set(name, value);
    }
    return new Response(answer.body, { status: answer.status, headers });
  } catch {
    return new Response("The download failed. Try again in a moment.", { status: 502 });
  }
}

export type Reply<T> = { ok: true; data: T } | { ok: false; status: number; problem: Problem };

const FAILED: Problem = {
  code: "unavailable",
  message: "Something went wrong on our side. Try again in a moment.",
};

type Verb = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

/** One request for each path and page, also when the page and its frame both need the answer. */
const read = cache((path: string) => send<unknown>("GET", path));

const PLANS_MS = 60_000;
let plans: { at: number; reply: Reply<unknown> } | null = null;

/** The plans configuration is public and the same for everybody, so this server keeps it for a
 * minute. The API still decides every limit from the database. */
async function readPlans(): Promise<Reply<unknown>> {
  if (plans && Date.now() - plans.at < PLANS_MS) return plans.reply;
  const reply = await read("/plans");
  if (reply.ok) plans = { at: Date.now(), reply };
  return reply;
}

/** Starts reading what the page needs later, so the requests run side by side. The page still
 * reads each answer with `api`, which also handles a failure. */
export function preload(...paths: string[]): void {
  for (const path of paths) void api("GET", path).catch(() => {});
}

/** Calls the API as the signed-in customer. Goes to the login page when the session has ended. */
export async function api<T>(
  method: Verb,
  path: string,
  body?: unknown,
  timeout = TIMEOUT_MS,
): Promise<Reply<T>> {
  if (method === "GET" && timeout === TIMEOUT_MS)
    return (await (path === "/plans" ? readPlans() : read(path))) as Reply<T>;
  return send<T>(method, path, body, timeout);
}

async function send<T>(
  method: Verb,
  path: string,
  body?: unknown,
  timeout = TIMEOUT_MS,
): Promise<Reply<T>> {
  const token = await accessToken();
  if (!token) redirect("/login");
  let response: Response;
  try {
    response = await fetch(`${base()}/api${path}`, {
      method,
      cache: "no-store",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(timeout),
    });
    // 204 No Content (for example resolving an alert) has no body to read.
    if (response.status === 204) return { ok: true, data: undefined as T };
    if (response.ok) return { ok: true, data: (await response.json()) as T };
  } catch {
    return { ok: false, status: 503, problem: FAILED };
  }
  if (response.status === 401) redirect("/login?notice=ended");
  if (response.status === 422) {
    const message = "Please check what you entered. Use one line of plain text in each field.";
    return { ok: false, status: 422, problem: { code: "invalid_input", message } };
  }
  const detail = await response
    .json()
    .then((json: { detail?: Problem }) => json.detail)
    .catch(() => undefined);
  // Signed in with the password only, on an account with two-factor sign-in (D-114).
  if (typeof detail === "object" && detail.code === "second_factor_required")
    redirect("/login/code");
  return {
    ok: false,
    status: response.status,
    problem: typeof detail === "object" && detail.message ? detail : FAILED,
  };
}
export type Keywords = Schemas["Keywords"];
export type NewPages = Schemas["NewPages"];
export type Report = Schemas["Report"];
export type Visibility = Schemas["Visibility"];
