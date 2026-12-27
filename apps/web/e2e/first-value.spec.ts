import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { expect, test } from "@playwright/test";

import { confirmationLink, noSidewaysScroll, signUp } from "./helpers";

const ROOT = join(import.meta.dirname, "../../..");

test("from sign-up to the dashboard, with a website that cannot be read", async ({
  page,
  browser,
}, testInfo) => {
  test.setTimeout(120_000);
  const shot = (name: string) =>
    page.screenshot({ path: testInfo.outputPath(`${name}.png`), fullPage: true });
  const email = `e2e-${Date.now()}@example.test`;
  const password = `local-${crypto.randomUUID()}`;
  // This name never exists (RFC 2606), so the test needs no other website. New for each run: one
  // website gets one free scan (BR-51).
  const website = `dental-${Date.now()}.example`;

  // Nobody gets in without an account, or before the address is confirmed.
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
  // Google and GitHub sign-in are off here (no OAuth apps), so the buttons say so.
  for (const name of ["Google", "GitHub"]) {
    await page.getByRole("button", { name: `Continue with ${name}` }).click();
    await expect(page.getByText(`${name} sign-in is not switched on yet.`)).toBeVisible();
  }
  await shot("login");
  await signUp(page, email, password);
  await shot("check-email");
  await page.goto("/login");
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();

  await page.goto(await confirmationLink(email));
  await expect(page.getByRole("heading", { name: "Add your website" })).toBeVisible();
  const cookies = await page.context().cookies();
  expect(cookies.filter((cookie) => cookie.name.startsWith("sb-")).length).toBeGreaterThan(0);
  expect(cookies.every((cookie) => cookie.httpOnly)).toBe(true);

  // A new account is on Free (D-138); agency.spec.ts sets it up there. This one is on Starter.
  await expect(page.getByText(/reads up to 10 public pages/)).toBeVisible();
  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "starter.sql")) },
  );
  await page.reload();
  await expect(page.getByText(/reads up to 50 public pages/)).toBeVisible();

  await page.getByLabel("Website").fill("http://127.0.0.1");
  await page.getByRole("button", { name: "Analyze" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "public website" })).toBeVisible();
  await expect(page.getByLabel("Website")).toHaveValue("http://127.0.0.1");

  await page.getByLabel("Website").fill(website);
  await page.getByText("Advanced details (optional)").click();
  await page.getByLabel("Services").fill("teeth whitening, dental implants");
  await page.getByLabel("Year founded").fill("2011");
  await page.getByRole("button", { name: "Analyze" }).click();
  await expect(page.getByRole("heading", { name: "Tell us about your business" })).toBeVisible({
    timeout: 60_000,
  });
  await expect(page.getByText("We could not open this website")).toBeVisible();
  await shot("details");

  // Back keeps the address.
  await page.getByRole("link", { name: "← Back" }).click();
  await expect(page.getByLabel("Website")).toHaveValue(website);
  await page.getByText("Advanced details (optional)").click();
  await expect(page.getByLabel("Year founded")).toHaveValue("2011");
  await page.getByRole("link", { name: "← Back" }).click();
  // The first step has a box with the same label.
  await expect(page.getByRole("heading", { name: "Tell us about your business" })).toBeVisible();

  await page.getByLabel("Business name").fill("Example Dental");
  await page.getByLabel("What you are, in the plural").fill("dentists");
  await page.getByLabel("City").fill("Lahore");
  await page.getByLabel("Country").selectOption("PK");
  await page.getByRole("button", { name: "Looks right, continue" }).click();
  await expect(page.getByRole("heading", { name: "Review questions" })).toBeVisible();
  // The plan's number is chosen, and no more can be (FR-2.12).
  await expect(page.getByText("15 / 15 selected")).toBeVisible();
  await expect(page.getByLabel("Finding dentists, question 1")).toHaveValue(
    "What are the best dentists in Lahore?",
  );
  await expect(page.getByLabel(/^Ask: Who is the best for teeth whitening/)).toBeChecked();
  await expect(
    page.getByLabel("Ask: Which dentists in Lahore are open on weekends?"),
  ).toBeDisabled();
  await page.getByLabel("Finding dentists, question 2").fill("Who fixes a broken tooth in Lahore?");
  await page.getByLabel("Ask: What are the top rated dentists in Lahore right now?").uncheck();
  await page.getByLabel("Ask: Which dentists in Lahore are open on weekends?").check();
  await noSidewaysScroll(page);
  await shot("questions");
  await page.getByRole("link", { name: "← Back" }).click();
  await expect(page.getByLabel("Business name")).toHaveValue("Example Dental");
  await page.getByRole("button", { name: "Looks right, continue" }).click();
  await expect(page.getByText("15 / 15 selected")).toBeVisible();

  // Without a key nothing is measured, and the screen says so.
  await expect(page.getByText("Measuring is not switched on yet")).toBeVisible();
  await page.getByRole("button", { name: "Save and continue" }).click();
  // Connections are optional. This server has no Google or GitHub app, and the step says so.
  await expect(page.getByRole("heading", { name: "Connect your accounts" })).toBeVisible();
  await expect(page.getByText("Not available yet")).toBeVisible();
  await expect(page.getByText("Not switched on yet")).toHaveCount(2);
  await noSidewaysScroll(page);
  await shot("connections-setup");
  await page.getByRole("link", { name: "← Back" }).click();
  await page.getByRole("button", { name: "Save and continue" }).click();
  await page.getByRole("link", { name: "Skip for now" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await expect(page.getByText("Not measured yet", { exact: true })).toBeVisible();
  await expect(page.getByText("No question has been asked yet.")).toBeVisible();
  await shot("dashboard-empty");

  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "results.sql")) },
  );
  // The last steps of setup, with Back on each (FR-2.14, FT-101).
  await page.goto("/dashboard");
  await page.getByRole("link", { name: "Finish setup" }).click();
  await expect(page.getByRole("heading", { name: "Analysis" })).toBeVisible();
  await expect(page.getByText("10 of 10 questions finished")).toBeVisible();
  await shot("analysis");
  await page.getByRole("link", { name: "← Back" }).click();
  await expect(page.getByRole("heading", { name: "Your questions" })).toBeVisible();
  await page.getByRole("link", { name: "Back to the analysis" }).click();
  await page.getByRole("link", { name: "Review competitors" }).click();
  await expect(page.getByRole("heading", { name: "Competitors", exact: true })).toBeVisible();
  await expect(page.getByText(/Competitor tracking starts on Starter/)).toBeVisible();
  await expect(page.getByText("named in 9 of 9 answers")).toBeVisible();
  await shot("setup-competitors");
  await page.getByRole("link", { name: "Continue" }).click();
  // Connections start on Starter: Free sees the locks, and can go on.
  await expect(page.getByRole("link", { name: /Connect Analytics\. Needs Starter/ })).toBeVisible();
  await page.getByRole("link", { name: "Skip for now" }).click();
  await expect(page.getByRole("heading", { name: "You’re all set" })).toBeVisible();
  await page.getByRole("link", { name: "← Back" }).click();
  await page.getByRole("link", { name: "Skip for now" }).click();
  await page.getByRole("button", { name: "Go to dashboard" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Finish setup" })).toHaveCount(0);
  const state = await page.context().storageState();
  for (const { name, colorScheme, width } of [
    { name: "light", colorScheme: "light", width: 1280 },
    { name: "dark", colorScheme: "dark", width: 1280 },
    { name: "phone", colorScheme: "light", width: 360 },
  ] as const) {
    const context = await browser.newContext({
      storageState: state,
      colorScheme,
      viewport: { width, height: 800 },
    });
    const view = await context.newPage();
    await view.goto("/dashboard");
    await expect(view.getByText("95% band 6–41 · 9 probes")).toBeVisible();
    // (0.50 x 19 + 0.35 x 52) / 0.85: Google presence is missing, and named (FR-2.3, D-115).
    await view.getByLabel("About Combined Visibility Index").click();
    await expect(view.getByText(/95% band 25–46.*across ChatGPT/)).toBeVisible();
    await expect(view.getByText("Google presence unavailable.")).toBeVisible();
    await expect(view.getByText("1 of 10 questions has no result")).toBeVisible();
    // Google data starts on Starter: Free sees the lock, not a number (FR-10.17, FT-73).
    await expect(view.getByRole("region", { name: "Your Google data, locked" })).toBeVisible();
    await view.keyboard.press("Escape");
    await expect(view.getByText("Google presence unavailable.")).toBeHidden();
    // The board: a press on a tile opens that answer.
    const asked = view.getByRole("row", { name: /What are the best dentists in Lahore\?/ });
    await asked.getByRole("button", { name: /^ChatGPT:/ }).click();
    await expect(view.getByRole("group", { name: "Answer" })).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({
      path: testInfo.outputPath(`dashboard-${name}.png`),
      fullPage: true,
    });
    // AI Queries: the same stored answers, on Free as a locked snapshot (FR-2.12).
    await view.goto("/queries");
    await expect(view.getByText("AI answers named you for 33% of your questions")).toBeVisible();
    await expect(view.getByText(/^95% band 12%–65%/)).toBeVisible();
    await expect(view.getByText(/one-time snapshot/)).toBeVisible();
    await expect(view.getByRole("button", { name: /^Pin/ })).toHaveCount(0);
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`queries-${name}.png`), fullPage: true });
    // Website Scan: the same stored checks, eligibility first (FR-2.15).
    await view.goto("/scan");
    await expect(view.getByRole("heading", { name: "Eligibility" })).toBeVisible();
    await expect(view.getByText("Pages the crawler could read")).toBeVisible();
    await expect(view.getByText(/Not checked yet: XML sitemap/)).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`scan-${name}.png`), fullPage: true });
    // Competitors starts on Starter: Free sees the lock (FR-10.14).
    await view.goto("/competitors");
    await expect(
      view.getByRole("heading", { name: "Competitors starts on the Starter plan" }),
    ).toBeVisible();
    await view.goto("/dashboard");
    if (name === "light") {
      // An answer is text. The tag in it is shown, not run.
      await view
        .getByRole("row", { name: /What are the best dentists in Lahore\?/ })
        .getByRole("button", { name: /^ChatGPT:/ })
        .click();
      await expect(view.getByRole("group", { name: "Answer" })).toContainText(
        "<script>alert(1)</script>",
      );
      await view.getByText(/^Sources \(/).click();
      await expect(view.getByRole("link", { name: "Best clinics" })).toHaveAttribute(
        "href",
        "https://list.example/best-clinics",
      );
      await view.getByRole("button", { name: "Switch between light and dark" }).click();
      await view.reload();
      await expect(view.locator("html")).toHaveAttribute("data-theme", "dark");
    }
    await context.close();
  }

  // The same account on Starter, with imported Google data (FR-8.1, FT-73).
  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "google.sql")) },
  );
  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "competitors.sql")) },
  );
  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "improve.sql")) },
  );
  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "blog.sql")) },
  );
  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "offsite.sql")) },
  );
  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "verdicts.sql")) },
  );
  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "page-builder.sql")) },
  );
  for (const { name, colorScheme, width } of [
    { name: "light", colorScheme: "light", width: 1280 },
    { name: "dark", colorScheme: "dark", width: 1280 },
    { name: "phone", colorScheme: "light", width: 360 },
  ] as const) {
    const context = await browser.newContext({
      storageState: state,
      colorScheme,
      viewport: { width, height: 800 },
    });
    const view = await context.newPage();
    await view.goto("/dashboard");
    const ai = view.getByRole("region", { name: "AI visits" });
    await expect(ai.getByText("10", { exact: true })).toBeVisible();
    await expect(ai.getByText(/^\d+ days to \d+ \w+ \d{4}/)).toBeVisible();
    await ai.getByLabel("About AI visits").click();
    await expect(ai.getByText(/referrals are undercounted/)).toBeVisible();
    await expect(view.getByRole("img", { name: /AI traffic over time/ })).toBeVisible();
    await expect(view.getByRole("cell", { name: "Pakistan" })).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`google-${name}.png`), fullPage: true });
    // Settings > Connections: the account, the property and "data as of" (FR-10.17, FT-117).
    await view.goto("/settings?tab=connections");
    await expect(view.getByText(/Connected as owner@example.test/)).toHaveCount(2);
    await expect(view.getByRole("button", { name: "Disconnect" })).toHaveCount(2);
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`connections-${name}.png`), fullPage: true });
    // Competitors: Share of Voice and a topic gap from stored rows (FR-3.2, FR-3.3, FT-102).
    await view.goto("/competitors");
    await expect(view.getByRole("heading", { name: "Competitors", level: 1 })).toBeVisible();
    await expect(view.getByText("60%").first()).toBeVisible();
    await expect(view.getByText(/1 of 2 on Starter/)).toBeVisible();
    await expect(view.getByLabel(/Smile Studio: 70%, 7 of 10 answers/)).toBeVisible();
    await expect(
      view.getByRole("img", { name: /Share of AI answers per brand, weekly/ }),
    ).toBeVisible();
    await expect(
      view.getByRole("button", { name: "Optimize: Teeth Whitening Prices" }),
    ).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`competitors-${name}.png`), fullPage: true });
    // AI Queries on a paid plan: a new query (FR-2.12). Asking needs an engine key, so it stops here.
    await view.goto("/queries");
    await view.getByRole("button", { name: "+ Test new query" }).click();
    await expect(view.getByText(/Uses 1 spot-check/)).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`new-query-${name}.png`), fullPage: true });
    // Improve Pages: the task, the fact guard's verdicts, export and Measure (FR-4.1 to FR-4.13).
    await view.goto("/improve");
    await expect(view.getByText("Diagnose, rewrite, check, export, measure")).toBeVisible();
    await expect(view.getByText(/Why this task/)).toBeVisible();
    await expect(
      view.getByRole("article", { name: "Proposed edit" }).getByText("Flagged"),
    ).toBeVisible();
    await expect(view.getByRole("button", { name: "Accept anyway" })).toBeVisible();
    await expect(view.getByRole("link", { name: "Download HTML" })).toBeVisible();
    await expect(
      view.getByRole("region", { name: "Preview of the fixed section" }).getByText(/Rs 2,000/),
    ).toBeVisible();
    await view.getByRole("tab", { name: "JSON-LD" }).click();
    await view.getByRole("button", { name: "Build JSON-LD" }).click();
    await expect(view.getByLabel("JSON-LD code")).toContainText('"@type": "Organization"');
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`jsonld-${name}.png`), fullPage: true });
    await view.getByRole("tab", { name: "Evidence" }).click();
    const fact = `Free parking behind the ${name} entrance`;
    await view.getByLabel("Add a fact").fill(fact);
    await view.getByRole("button", { name: "Add fact" }).click();
    await expect(view.getByText(fact)).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`evidence-${name}.png`), fullPage: true });
    await view.getByRole("button", { name: `Delete: ${fact}` }).click();
    await expect(view.getByText(fact)).toHaveCount(0);
    await view.getByRole("tab", { name: "Measure" }).click();
    const measure = view.getByRole("region", { name: "Measure" });
    await expect(
      measure.getByText("Waiting for enough weekly snapshots", { exact: true }),
    ).toBeVisible();
    await measure.getByText("What this shows").click();
    await expect(measure.getByText(/not proof of cause/)).toBeVisible();
    await expect(measure.getByRole("button", { name: "Yes, it is live" })).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`improve-${name}.png`), fullPage: true });
    // Blog Writer: the topic, the draft in the editor with its checks, output and observation.
    await view.goto("/blog-writer");
    await expect(view.getByRole("heading", { name: "Blog Writer", level: 1 })).toBeVisible();
    await view.getByRole("link", { name: /: Dentist fees in Lahore$/ }).click();
    await expect(view.getByRole("textbox", { name: "Article text" })).toBeVisible();
    await expect(view.getByRole("button", { name: "Copy", exact: true })).toBeVisible();
    await expect(view.getByText("Not found on your site yet", { exact: true })).toBeVisible();
    await view.getByRole("button", { name: "Preview" }).click();
    await expect(
      view.getByText("[ADD VERIFIED STAT]").locator("visible=true").first(),
    ).toBeVisible();
    await expect(view.getByRole("button", { name: "Suggest metadata (1 credit)" })).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`blog-${name}.png`), fullPage: true });
    // Off-Site: from stored citations only, with drafts the owner copies (FR-7.1 to FR-7.9).
    await view.goto("/offsite");
    await expect(view.getByRole("heading", { name: "Off-Site", level: 1 })).toBeVisible();
    await expect(view.getByRole("region", { name: "Off-Site summary" })).toBeVisible();
    await expect(
      view.getByRole("link", { name: "Best dentist in Lahore?", exact: true }),
    ).toBeVisible();
    await expect(view.getByText("Google Business Profile")).toBeVisible();
    await expect(
      view.getByRole("link", { name: "Get listed: lahore-business-directory.example" }),
    ).toBeVisible();
    await view.getByRole("link", { name: "Draft reply: Best dentist in Lahore?" }).click();
    await expect(view.getByRole("textbox", { name: /^Reply/ })).toHaveValue(/^Disclosure:/);
    await expect(view.getByRole("list", { name: "Live checks" })).toBeVisible();
    await expect(view.getByRole("button", { name: /^(post|send|submit)/i })).toHaveCount(0);
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`offsite-${name}.png`), fullPage: true });
    // Results: the stored held-out verdict, its counts and band, and the method (FR-8.8, FT-91).
    await view.goto("/results");
    await expect(view.getByRole("heading", { name: "Results", level: 1 })).toBeVisible();
    await expect(view.getByText("1 of 12 → 8 of 9")).toBeVisible();
    await expect(view.getByText("+83 pts")).toBeVisible();
    await expect(view.getByRole("img", { name: /band \+44 to \+121, Helped/ })).toBeVisible();
    await view.getByLabel("About How a verdict is decided").click();
    await expect(view.getByText(/observed after you published, not proof of cause/)).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`results-${name}.png`), fullPage: true });
    // Page Builder on Starter: the warning and the patterns, with the template locked (FR-6.1).
    await view.goto("/page-builder");
    await expect(
      view.getByRole("heading", { name: "Page Builder: service and area pages", level: 1 }),
    ).toBeVisible();
    await view.getByLabel("About Check before you publish").click();
    await expect(view.getByText(/near-identical pages can harm your whole site/)).toBeVisible();
    await expect(view.getByRole("cell", { name: "dentist in {city}" })).toBeVisible();
    await expect(view.getByRole("link", { name: /Create template\. Needs Pro\./ })).toBeVisible();
    await noSidewaysScroll(view);
    await view.screenshot({ path: testInfo.outputPath(`pages-${name}.png`), fullPage: true });
    await view.goto("/dashboard");
    const changes = view.getByRole("region", { name: "Did the changes work?" });
    await expect(changes.getByText("Helped", { exact: true })).toBeVisible();
    await expect(changes.getByRole("link", { name: "Open Results" })).toBeVisible();
    if (name === "light") {
      // A forged or expired Google callback connects nothing, and the code leaves the address bar.
      await view.goto(`/settings/google/callback?state=${"x".repeat(43)}&code=4%2Fmade-up`);
      await expect(view).toHaveURL(/\/settings\?tab=connections&notice=google-expired$/);
      await expect(view.getByText("That Google window expired. Connect again.")).toBeVisible();
      // GitHub: the App is not registered in CI, so it says so; a forged callback connects nothing.
      await expect(view.getByText("Not available yet")).toBeVisible();
      await view.goto(
        `/settings/github/callback?state=${"x".repeat(43)}&installation_id=7&code=made-up`,
      );
      await expect(view).toHaveURL(/\/settings\?tab=connections&notice=github-expired$/);
      await expect(view.getByText("That GitHub window expired. Connect again.")).toBeVisible();
    }
    await context.close();
  }

  // A measured brand has finished its setup.
  await page.goto("/setup");
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.getByLabel("Your account").click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
});

test("a confirmation link opened in another browser still confirms", async ({ page, browser }) => {
  const email = `e2e-other-${Date.now()}@example.test`;
  const password = `local-${crypto.randomUUID()}`;
  await signUp(page, email, password);
  const phone = await browser.newContext();
  const other = await phone.newPage();
  await other.goto(await confirmationLink(email));
  await expect(other.getByText("Your email address is confirmed")).toBeVisible();
  await phone.close();

  await page.goto("/login");
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password").fill("a wrong password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("The email or the password is not right.")).toBeVisible();
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Add your website" })).toBeVisible();
});
