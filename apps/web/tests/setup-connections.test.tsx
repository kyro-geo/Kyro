import { renderToReadableStream } from "react-dom/server";
import { beforeEach, expect, test, vi } from "vitest";

const answers = vi.hoisted(() => ({ map: {} as Record<string, unknown> }));
vi.mock("@/lib/api", () => ({
  api: async (_: string, path: string) =>
    path in answers.map
      ? { ok: true, status: 200, data: answers.map[path] }
      : { ok: false, status: 500, problem: { message: `no answer for ${path}` } },
}));
vi.mock("@/lib/brand", () => ({ chooseBrand: async (brands: unknown[]) => brands[0] }));
vi.mock("@/app/setup/forms", () => ({
  FinishForm: () => null,
  ProfileForm: () => "profile form",
  QuestionsForm: () => null,
  ScanAgainForm: () => null,
  WebsiteForm: () => null,
}));
vi.mock("@/app/settings/actions", () => {
  const names = ["chooseGitHub", "chooseGoogle", "disconnectGitHub", "disconnectGoogle"];
  return Object.fromEntries([...names, "startGitHub", "startGoogle"].map((n) => [n, "/done"]));
});
vi.mock("@/app/setup/ask-again", () => ({ AskAgain: () => null }));
vi.mock("@/app/competitors/picker", () => ({ CompetitorPicker: () => null }));
vi.mock("@/components/refresh", () => ({ Refresh: () => null }));
vi.mock("next/navigation", () => ({
  redirect: (url: string) => {
    throw new Error(`redirect:${url}`);
  },
}));

import SetupPage from "@/app/setup/page";

const BRAND = "/brands/b1";
const google = (...active: string[]) => ({
  available: true,
  connections: active.map((provider) => ({
    provider,
    status: "active",
    google_email: "owner@example.test",
    property: "p",
    property_name: "My property",
    imported_through: null,
    error_code: null,
  })),
});
const github = (repository: string | null, connected = repository !== null) => ({
  available: true,
  allowed: true,
  connected,
  repository,
});
const signedInWith = (...providers: string[]) => ({
  sign_in_methods: providers.map((provider) => ({ provider })),
});

beforeEach(() => {
  answers.map = {
    "/brands": [
      {
        id: "b1",
        name: "Example Dental",
        category: "dentists",
        domain: "dental.example",
        status: "active",
        setup_finished: false,
        results_hidden: false,
        crawl: { status: "failed" },
      },
    ],
    "/account/entitlements": { features: { google_data: true, export: true } },
    "/plans": { plans: [] },
    "/account/security": signedInWith("email"),
    [`${BRAND}/google`]: google(),
    [`${BRAND}/github`]: github(null),
    [`${BRAND}/scores`]: [],
    [`${BRAND}/github/repositories`]: ["me/site", "me/other"],
  };
});

async function show(query: Record<string, string>): Promise<string> {
  const page = await SetupPage({
    params: Promise.resolve({}),
    searchParams: Promise.resolve(query),
  });
  const stream = await renderToReadableStream(page);
  await stream.allReady;
  const html = await new Response(stream).text();
  return html.replaceAll("<!-- -->", "").replaceAll("&amp;", "&");
}
const count = (html: string, text: string) => html.split(text).length - 1;

test.each([
  { case: "nothing", products: [], repo: null, named: null },
  { case: "GitHub only", products: [], repo: "me/site", named: "GitHub" },
  { case: "Search Console only", products: ["gsc"], repo: null, named: "Search Console" },
  { case: "Analytics only", products: ["ga4"], repo: null, named: "Google Analytics" },
  {
    case: "both Google products",
    products: ["gsc", "ga4"],
    repo: null,
    named: "Search Console, Google Analytics",
  },
  {
    case: "GitHub and one Google product",
    products: ["gsc"],
    repo: "me/site",
    named: "Search Console, GitHub",
  },
  {
    case: "everything",
    products: ["gsc", "ga4"],
    repo: "me/site",
    named: "Search Console, Google Analytics, GitHub",
  },
])("with $case connected, the step and the last page say so", async ({ products, repo, named }) => {
  answers.map[`${BRAND}/google`] = google(...products);
  answers.map[`${BRAND}/github`] = github(repo);
  const step = await show({ step: "connections" });
  expect(count(step, ">Connected</span>")).toBe(products.length + (repo ? 1 : 0));
  expect(count(step, ">Connect Google</button>")).toBe(2 - products.length);
  expect(count(step, ">Connect GitHub</button>")).toBe(repo ? 0 : 1);
  expect(count(step, "repository me/site")).toBe(repo ? 1 : 0);
  expect(step).toContain(named ? ">Continue</a>" : ">Skip for now</a>");
  expect(step).toContain('href="/setup?step=complete"');
  // Every form comes back to setup, not to Settings.
  expect(count(step, 'name="from" value="setup"')).toBe(count(step, "<form"));

  const last = await show({ step: "complete" });
  if (named) expect(last).toContain(`Connected: ${named}. `);
  else expect(last).not.toContain("Connected:");
  expect(last.includes("Connect the rest")).toBe(named?.split(", ").length !== 3);
});

test("someone who signs in with GitHub is only asked for the repository", async () => {
  answers.map["/account/security"] = signedInWith("github");
  const step = await show({ step: "connections" });
  expect(step).toContain("You sign in with GitHub, so only your site’s repository is missing.");
  expect(step).toContain(">Choose repository</button>");
  expect(step).not.toContain(">Connect GitHub</button>");
});

test("GitHub without a chosen repository is not connected yet", async () => {
  answers.map[`${BRAND}/github`] = github(null, true);
  const step = await show({ step: "connections", notice: "github-connected" });
  expect(step).toContain("GitHub is connected. Choose the repository that holds your site.");
  expect(step).toContain('<option value="me/other">');
  expect(step).toContain(">Skip for now</a>");
});

test("a plan without connections shows the locks", async () => {
  answers.map["/account/entitlements"] = { features: {} };
  const step = await show({ step: "connections" });
  expect(count(step, 'href="/settings?tab=billing"')).toBe(3);
  expect(step).not.toContain("<form");
  expect(step).toContain(">Skip for now</a>");
});

test("a failure is an alert, and an unknown notice shows nothing", async () => {
  expect(await show({ step: "connections", notice: "google-denied" })).toContain(
    'role="alert">Google access was not given',
  );
  expect(await show({ step: "connections", notice: "<b>" })).not.toContain("note error");
});

test("the step is there while measuring is off, and then leads to the dashboard", async () => {
  Object.assign((answers.map["/brands"] as object[])[0]!, { status: "setup" });
  const step = await show({ step: "connections" });
  expect(step).toContain("Connect your accounts");
  expect(step).toContain('href="/dashboard"');
  expect(step).toContain('href="/setup?step=questions"');
  // The business details come first.
  Object.assign((answers.map["/brands"] as object[])[0]!, { category: null });
  expect(await show({ step: "connections" })).toContain("profile form");
});
