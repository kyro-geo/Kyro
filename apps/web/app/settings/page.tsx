import Link from "next/link";
import type { Metadata } from "next";
import type { ReactNode } from "react";

import { LockedButton, LockedCard } from "@/components/locks";
import { Pending } from "@/components/pending";
import { preloadShell, Shell } from "@/components/shell";
import {
  api,
  type AccountProfile,
  type AccountRights,
  type AccountSecurity,
  type Billing,
  type Brand,
  type BrandOverview,
  type Catalog,
  type GitHubStatus,
  type GoogleChoices,
  type GoogleStatus,
  type Notifications,
  type Usage,
} from "@/lib/api";
import { switchBrand } from "@/app/brands/actions";
import { chooseBrand } from "@/lib/brand";
import { lockFor, type Lock } from "@/lib/locks";
import { PROVIDER_NAMES, PROVIDERS } from "@/lib/providers";
import { enabledProviders } from "@/lib/sign-in-options";
import { countries, date, dateTime } from "@/lib/words";

import {
  chooseGitHub,
  chooseGoogle,
  disconnectGitHub,
  disconnectGoogle,
  endOtherSessions,
  endSession,
  startGitHub,
  startGoogle,
} from "./actions";
import { BILLING_FAILURES, BILLING_NOTICES, BillingTab, UsageTab } from "./billing";
import {
  DeleteAccountForm,
  DeleteBrandForm,
  EmailForm,
  PasswordForm,
  ProfileForm,
  AlertForm,
  WeeklyEmailForm,
} from "./forms";
import styles from "./settings.module.css";
import { TwoFactor } from "./two-factor";

export const metadata: Metadata = { title: "Settings · Kyro" };

// FR-10.9: seven tabs, in the prototype's order.
const TABS = [
  { id: "profile", name: "Profile" },
  { id: "brands", name: "Brands" },
  { id: "billing", name: "Plan & billing" },
  { id: "usage", name: "Usage" },
  { id: "connections", name: "Connections" },
  { id: "notifications", name: "Notifications" },
  { id: "security", name: "Security & data" },
] as const;
type Tab = (typeof TABS)[number]["id"];

const NOTICES: Record<string, string> = {
  ended: "Every other session is signed out.",
  failed: "That did not work. Try again in a moment.",
  "email-half": "One link opened. Now open the link sent to your other address.",
  email: "Your email address is changed.",
  "two-factor-on":
    "Two-factor sign-in is on. Every other device is signed out, and Kyro asks for a code from now on.",
  "two-factor-off": "Two-factor sign-in is off.",
  "google-connected": "Google is connected. Choose a property for each product.",
  "google-chosen": "Saved. The first import runs within the hour.",
  "google-expired": "That Google window expired. Connect again.",
  "google-denied": "Google access was not given, so nothing was connected.",
  "google-no-access":
    "Google gave no access to Analytics or Search Console. Connect again and tick both boxes.",
  "google-plan": "Google data starts on Starter.",
  "brand-deleted": "The brand is deleted. Its Google and GitHub connections have ended.",
  "google-busy": "Finish the Google window you opened first, or wait ten minutes.",
  "google-disconnected": "Google is disconnected, and Kyro's access at Google is removed.",
  "google-disconnected-here":
    "Google is disconnected here. The same Google account is still used by another brand, so remove Kyro at myaccount.google.com/permissions once no brand needs it.",
  "google-failed": "That did not work. Try again in a moment.",
  "github-connected": "GitHub is connected. Choose the repository that holds your site.",
  "github-chosen": "Saved. Improve Pages can now open pull requests there.",
  "github-expired": "That GitHub window expired. Connect again.",
  "github-not-yours":
    "That GitHub installation is not one your GitHub account can use, so nothing was connected.",
  "github-plan": "GitHub pull requests start on Starter.",
  "github-busy": "Finish the GitHub window you opened first, or wait ten minutes.",
  "github-disconnected":
    "GitHub is disconnected here. To remove Kyro's access fully, uninstall the Kyro app in your GitHub settings.",
  "github-failed": "That did not work. Try again in a moment.",
};
const FAILURES = new Set([
  "failed",
  "google-failed",
  "google-expired",
  "google-denied",
  "google-no-access",
  "github-failed",
  "github-expired",
  "github-not-yours",
]);

export default async function SettingsPage({ searchParams }: PageProps<"/settings">) {
  preloadShell();
  const { tab: asked, notice, choose, currency, period, downgrade, cancel } = await searchParams;
  const tab: Tab = TABS.find((t) => t.id === asked)?.id ?? "profile";
  const [brands, rights, catalog] = await Promise.all([
    api<Brand[]>("GET", "/brands"),
    api<AccountRights>("GET", "/account/entitlements"),
    api<Catalog>("GET", "/plans"),
  ]);
  const current = brands.ok ? await chooseBrand(brands.data) : undefined;
  const lock = (feature: string): Lock | null =>
    rights.ok && catalog.ok ? lockFor(catalog.data.plans, rights.data.features, feature) : null;
  const planName = (id: string): string =>
    (catalog.ok ? catalog.data.plans.find((p) => p.id === id)?.name : undefined) ?? id;
  const message =
    typeof notice === "string" ? (NOTICES[notice] ?? BILLING_NOTICES[notice]) : undefined;
  const failed = FAILURES.has(String(notice)) || BILLING_FAILURES.has(String(notice));
  return (
    <Shell brand={current} current="settings">
      <div>
        <h1>Settings</h1>
        <p className="muted">
          Profile, brands, plan, usage, connections, notifications and security
        </p>
      </div>
      <nav className="tabs" aria-label="Settings">
        {TABS.map((t) => (
          <Link
            key={t.id}
            href={`/settings?tab=${t.id}`}
            aria-current={t.id === tab ? "page" : undefined}
          >
            {t.name}
            <Pending />
          </Link>
        ))}
      </nav>
      {message && (
        <p className={failed ? "note error" : "note info"} role="status">
          {message}
        </p>
      )}
      {tab === "profile" && <ProfileTab />}
      {tab === "brands" && <BrandsTab current={current} catalog={catalog} />}
      {tab === "billing" && (
        <BillingSection
          rights={rights}
          catalog={catalog}
          brands={brands}
          currency={currency === "PKR" ? "PKR" : "USD"}
          period={period === "year" ? "year" : "month"}
          downgrade={typeof downgrade === "string" ? downgrade : null}
          cancelling={cancel === "1"}
        />
      )}
      {tab === "usage" && <UsageSection costs={catalog.ok ? catalog.data.credit_costs : {}} />}
      {tab === "connections" && (
        <ConnectionsTab
          lock={lock}
          brands={brands}
          choose={typeof choose === "string" ? choose : undefined}
        />
      )}
      {tab === "notifications" && <NotificationsTab lock={lock} planName={planName} />}
      {tab === "security" && <SecurityTab brands={brands} />}
    </Shell>
  );
}

function Failed({ message }: { message: string }) {
  return (
    <p className="note error" role="alert">
      {message}
    </p>
  );
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="card" aria-label={title}>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function Line({
  title,
  detail,
  children,
}: {
  title: string;
  detail: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className={styles.line}>
      <div>
        <strong>{title}</strong>
        <div className="muted">{detail}</div>
      </div>
      {children}
    </div>
  );
}

async function ProfileTab() {
  const profile = await api<AccountProfile>("GET", "/account/profile");
  if (!profile.ok) return <Failed message={profile.problem.message} />;
  return (
    <>
      <Card title="Profile">
        <ProfileForm profile={profile.data} countries={countries} />
      </Card>
      <Card title="Email">
        <EmailForm email={profile.data.email} />
      </Card>
    </>
  );
}

async function BrandsTab({
  current,
  catalog,
}: {
  current: Brand | undefined;
  catalog: Awaited<ReturnType<typeof api<Catalog>>>;
}) {
  const overview = await api<BrandOverview>("GET", "/account/brands");
  if (!overview.ok) return <Failed message={overview.problem.message} />;
  const { brands, brand_slots: slots, questions } = overview.data;
  const live = brands.filter((b) => b.status !== "archived");
  const archived = brands.filter((b) => b.returns_on_upgrade);
  const limit = slots.limit;
  // The plan with the most brands, from the plans configuration.
  const most = catalog.ok
    ? catalog.data.plans.reduce<Catalog["plans"][number] | undefined>(
        (best, plan) => ((plan.limits.brands ?? 0) > (best?.limits.brands ?? 0) ? plan : best),
        undefined,
      )
    : undefined;
  const room = limit === null || slots.used < limit;
  return (
    <Card title="Brands">
      <div className={styles.limit}>
        <p className="muted">
          {limit === 1
            ? `Your plan covers one brand.${most && (most.limits.brands ?? 0) > 1 ? ` ${most.name} covers up to ${most.limits.brands} brands in one account.` : ""}`
            : `Your brands share ${questions.limit ?? "unlimited"} tracked questions and one credit balance; each brand has its own questions, competitors, scores and connections.`}
        </p>
        {limit !== null && (
          <span className="tag push">
            {slots.used} of {limit}
          </span>
        )}
      </div>
      {live.length > 1 && questions.limit !== null && (
        <p className="muted">
          Tracked questions in use across brands: {questions.used} of {questions.limit}.
        </p>
      )}
      {live.length === 0 ? (
        <p>
          No brand yet. <Link href="/setup">Add your website</Link>.
        </p>
      ) : (
        <div>
          <table className={styles.stacked}>
            <caption className="hidden-text">Your brands</caption>
            <thead>
              <tr>
                <th scope="col">Brand</th>
                <th scope="col">Status</th>
                <th scope="col">Questions</th>
                <th scope="col">Competitors</th>
                <th scope="col">
                  <span className="hidden-text">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {live.map((b) => (
                <tr key={b.id}>
                  <td>
                    <strong>{b.name ?? b.domain}</strong>
                    <br />
                    <small className="muted">{b.domain}</small>
                  </td>
                  <td>
                    <span className={b.measured ? "tag success" : "tag warning"}>
                      {b.measured
                        ? "Measured"
                        : b.status === "setup"
                          ? "Setting up"
                          : "First measurement"}
                    </span>{" "}
                    {b.id === current?.id && <span className="tag">Active</span>}
                  </td>
                  <td data-label="Questions">{b.questions}</td>
                  <td data-label="Competitors">{b.competitors}</td>
                  <td>
                    {b.id !== current?.id && (
                      <form action={switchBrand}>
                        <input type="hidden" name="brand" value={b.id} />
                        <button type="submit">Switch</button>
                      </form>
                    )}
                    {live.length > 1 && (
                      <DeleteBrandForm brand={b.id} domain={b.domain} name={b.name ?? b.domain} />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="row">
        {room ? (
          <>
            <Link className="button primary" href="/setup?step=website&add=1">
              + Add brand
            </Link>
            {limit !== null && (
              <span className="muted">
                {limit - slots.used} more on your plan. Adding a brand runs the setup for it.
              </span>
            )}
          </>
        ) : (
          <>
            {limit === 1 ? (
              <a className="button" href="/settings?tab=billing">
                <span aria-hidden="true">🔒</span> Add brand
              </a>
            ) : (
              <button type="button" disabled>
                <span aria-hidden="true">🔒</span> Add brand
              </button>
            )}
            <span className="muted">
              {limit === 1
                ? `Upgrade${most ? ` to ${most.name}` : ""} to manage more client brands.`
                : `You are using all ${limit} brands. Delete one to add another.`}
            </span>
          </>
        )}
      </div>
      {archived.length > 0 && (
        <p className="note info">
          Archived after a downgrade, history kept:{" "}
          {archived.map((b) => b.name ?? b.domain).join(", ")}. They return if you move back to a
          plan with more brands.
        </p>
      )}
    </Card>
  );
}

async function BillingSection({
  rights,
  catalog,
  brands,
  ...choice
}: {
  rights: Reply<AccountRights>;
  catalog: Reply<Catalog>;
  brands: Reply<Brand[]>;
  currency: "USD" | "PKR";
  period: "month" | "year";
  downgrade: string | null;
  cancelling: boolean;
}) {
  const billing = await api<Billing>("GET", "/billing");
  if (!rights.ok) return <Failed message={rights.problem.message} />;
  if (!catalog.ok) return <Failed message={catalog.problem.message} />;
  if (!billing.ok) return <Failed message={billing.problem.message} />;
  return (
    <BillingTab
      rights={rights.data}
      billing={billing.data}
      catalog={catalog.data}
      brands={brands.ok ? brands.data : []}
      {...choice}
    />
  );
}

async function UsageSection({ costs }: { costs: Record<string, number> }) {
  const usage = await api<Usage>("GET", "/account/usage");
  if (!usage.ok) return <Failed message={usage.problem.message} />;
  return <UsageTab usage={usage.data} costs={costs} />;
}

type Reply<T> = Awaited<ReturnType<typeof api<T>>>;
const PRODUCTS = [
  {
    id: "gsc",
    name: "Google Search Console",
    about: "Clicks, impressions and keyword positions. Read-only.",
    connect: "Connect Search Console",
  },
  {
    id: "ga4",
    name: "Google Analytics 4",
    about: "AI visits, channels and countries. Read-only.",
    connect: "Connect Analytics",
  },
] as const;

async function ConnectionsTab({
  lock,
  brands,
  choose,
}: {
  lock: (feature: string) => Lock | null;
  brands: Reply<Brand[]>;
  choose: string | undefined;
}) {
  const github = lock("export"); // The same feature the API gates GitHub on.
  const google = lock("google_data");
  const list = brands.ok ? brands.data : [];
  const [statuses, gitStatuses] = await Promise.all([
    Promise.all(list.map((b) => api<GoogleStatus>("GET", `/brands/${b.id}/google`))),
    Promise.all(list.map((b) => api<GitHubStatus>("GET", `/brands/${b.id}/github`))),
  ]);
  return (
    <>
      <Card title="Connections">
        <p className="muted">
          Numbers from these accounts are tagged “Your accounts”. Google access is read-only; GitHub
          uses the minimum scopes. {list.length > 1 && "Each brand has its own connections."}
        </p>
        {!brands.ok && <Failed message={brands.problem.message} />}
        {google &&
          PRODUCTS.map((product) => (
            <Line key={product.id} title={product.name} detail={product.about}>
              <LockedButton lock={google}>{product.connect}</LockedButton>
            </Line>
          ))}
        {!google &&
          list.map((brand, index) => (
            <GoogleBrand
              key={brand.id}
              brand={brand}
              status={statuses[index]}
              titled={list.length > 1}
              choose={choose === brand.id}
            />
          ))}
        {github ? (
          <Line
            title="GitHub"
            detail="Open pull requests with fixes. Pull requests only, never merges."
          >
            <LockedButton lock={github}>Connect GitHub</LockedButton>
          </Line>
        ) : (
          list.map((brand, index) => (
            <GitHubBrand
              key={brand.id}
              brand={brand}
              status={gitStatuses[index]}
              titled={list.length > 1}
            />
          ))
        )}
      </Card>
    </>
  );
}

/**
 * GitHub for one brand (D-065): connect through the Kyro GitHub App, then choose one repository
 * the customer's own GitHub account can push to.
 */
async function GitHubBrand({
  brand,
  status,
  titled,
}: {
  brand: Brand;
  status: Reply<GitHubStatus> | undefined;
  titled: boolean;
}) {
  const title = titled ? `GitHub · ${brand.name ?? brand.domain}` : "GitHub";
  const about = "Open pull requests with fixes. Pull requests only, never merges.";
  if (!status?.ok) return <Failed message="Your GitHub connection could not be loaded." />;
  const { available, connected, repository } = status.data;
  const hidden = <input type="hidden" name="brand" value={brand.id} />;
  if (!available)
    return (
      <Line title={title} detail={`${about} Not set up on this Kyro server yet.`}>
        <span className="tag">Not available yet</span>
      </Line>
    );
  if (!connected)
    return (
      <Line title={title} detail={about}>
        <form action={startGitHub}>
          {hidden}
          <button className="button">Connect GitHub</button>
        </form>
      </Line>
    );
  const repositories = repository
    ? null
    : await api<string[]>("GET", `/brands/${brand.id}/github/repositories`);
  return (
    <>
      <Line
        title={title}
        detail={
          repository ? `Pull requests go to ${repository}.` : "Choose the repository of your site."
        }
      >
        <form action={disconnectGitHub}>
          {hidden}
          <button className="button">Disconnect GitHub</button>
        </form>
      </Line>
      {repositories &&
        (repositories.ok && repositories.data.length > 0 ? (
          <form action={chooseGitHub} className="row">
            {hidden}
            <label htmlFor={`repo-${brand.id}`}>Repository</label>
            <select id={`repo-${brand.id}`} name="repository" required>
              {repositories.data.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            <button className="button">Save</button>
          </form>
        ) : (
          <p className="muted">
            {repositories.ok
              ? "Your GitHub account cannot push to any repository of this installation."
              : "The repositories could not be loaded."}
          </p>
        ))}
    </>
  );
}

async function GoogleBrand({
  brand,
  status,
  titled,
  choose,
}: {
  brand: Brand;
  status: Reply<GoogleStatus> | undefined;
  titled: boolean;
  choose: boolean;
}) {
  if (!status?.ok) return <Failed message="Your Google connections could not be loaded." />;
  const { available, connections } = status.data;
  const find = (id: string) => connections.find((c) => c.provider === id);
  const picking = choose || connections.some((c) => c.status === "choose_property");
  const choices = picking
    ? await api<GoogleChoices>("GET", `/brands/${brand.id}/google/properties`)
    : null;
  const label = titled ? ` · ${brand.name ?? brand.domain}` : "";
  const connect = (text: string) =>
    available ? (
      <form action={startGoogle}>
        <input type="hidden" name="brand" value={brand.id} />
        <button type="submit">{text}</button>
      </form>
    ) : (
      <span className="tag">Not switched on yet</span>
    );
  return (
    <>
      {PRODUCTS.map((product) => {
        const found = find(product.id);
        const options = choices?.ok ? choices.data[product.id] : null;
        let detail: ReactNode = product.about;
        let action: ReactNode = connect("Connect Google");
        if (found?.status === "reconnect") {
          detail = `Google access has ended (${found.google_email ?? "unknown account"}). History is kept.`;
          action = connect("Reconnect");
        } else if (found?.status === "active") {
          detail = (
            <>
              Connected as {found.google_email ?? "a Google account"} · “{found.property_name}” ·
              read-only ·{" "}
              {found.imported_through
                ? `data as of ${date(found.imported_through)}`
                : "first import within the hour"}
              {found.error_code && ` · last import failed (${found.error_code})`}
            </>
          );
          action = (
            <>
              <span className="tag success">Connected</span>
              <a className="button" href={`/settings?tab=connections&choose=${brand.id}`}>
                Change property
              </a>
            </>
          );
        }
        const showChoice = found && (found.status === "choose_property" || (choose && found));
        return (
          <Line key={product.id} title={`${product.name}${label}`} detail={detail}>
            {showChoice && options ? (
              <form action={chooseGoogle} className="row">
                <input type="hidden" name="brand" value={brand.id} />
                <input type="hidden" name="product" value={product.id} />
                <label>
                  <span className="muted">
                    Choose {product.id === "ga4" ? "a property" : "a site"}
                  </span>{" "}
                  <select name="property" defaultValue={found.property ?? undefined} required>
                    {options.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.account ? `${o.account} · ${o.name}` : o.name}
                      </option>
                    ))}
                  </select>
                </label>
                <button type="submit">Save</button>
              </form>
            ) : showChoice ? (
              <span className="muted">
                {choices && !choices.ok
                  ? choices.problem.message
                  : "This Google account has none to choose."}
              </span>
            ) : (
              action
            )}
          </Line>
        );
      })}
      {connections.length > 0 && (
        <form action={disconnectGoogle} className={styles.line}>
          <input type="hidden" name="brand" value={brand.id} />
          <div>
            <strong>Disconnect Google{label}</strong>
            <div className="muted">
              Kyro deletes its access at once. Imported history stays unless you tick the box.
            </div>
            <label className={styles.tick}>
              <input type="checkbox" name="delete_data" /> Also delete the imported Google data
            </label>
          </div>
          <button type="submit">Disconnect</button>
        </form>
      )}
    </>
  );
}

const ALERT_NAMES: Record<string, string> = {
  pdf_report: "Monthly report",
  alert_real_change: "A real change in a score",
  alert_fix_verified: "A fix verified",
  alert_new_competitor_page: "A new competitor page",
  alert_broken_connection: "A broken connection",
  alert_usage_limit: "Usage near a limit (80%)",
};

const ALERT_DETAILS: Record<string, string> = {
  pdf_report: "On the 1st of each month: a link to the report, which you save as a PDF.",
  alert_real_change: "Only when the new range no longer overlaps the last one.",
  alert_fix_verified: "When a later measurement shows a result for a fix.",
  alert_new_competitor_page: "From the daily sitemap check.",
  alert_broken_connection: "Google or GitHub needs reconnecting.",
  alert_usage_limit: "At 80% of your credits, questions or drafts.",
};

/** FR-10.18, API-52: only built emails get a switch (D-080); billing emails are always on. */
async function NotificationsTab({
  lock,
  planName,
}: {
  lock: (feature: string) => Lock | null;
  planName: (id: string) => string;
}) {
  const reply = await api<Notifications>("GET", "/account/notifications");
  if (!reply.ok) return <Failed message={reply.problem.message} />;
  const { preferences, billing_always_on, undeliverable } = reply.data;
  const weekly = preferences.find((p) => p.id === "weekly_email");
  const weeklyLock =
    lock("weekly_email") ??
    (weekly?.required_plan
      ? { id: weekly.required_plan, name: planName(weekly.required_plan) }
      : null);
  return (
    <>
      {undeliverable && (
        <p className="note error" role="alert">
          {undeliverable === "bounced"
            ? "Emails to your address bounced, so Kyro stopped sending them (billing emails excepted). Change your email address in Profile to start again."
            : "Your address marked a Kyro email as spam, so Kyro stopped sending them (billing emails excepted). Change your email address in Profile to start again."}
        </p>
      )}
      {weeklyLock ? (
        <LockedCard title="Weekly email" lock={weeklyLock}>
          Score change, top fixes, competitors, cited sources and new verdicts, every week. Says “No
          visible change yet” when nothing moved.
        </LockedCard>
      ) : !weekly?.available ? (
        <Card title="Weekly email">
          <p className="muted">
            Not available yet. When it starts, it is on by default and every email has a one-click
            unsubscribe link.
          </p>
        </Card>
      ) : (
        <Card title="Weekly email">
          <p className="muted">
            Every Monday: the score change per engine (or “within noise”), the top three fixes,
            competitor changes, new and lost cited sources, and new verdicts. Each email has a
            one-click unsubscribe link.
          </p>
          <WeeklyEmailForm on={weekly.on} />
        </Card>
      )}
      <Card title="Alerts and reports">
        {preferences
          .filter((p) => p.id !== "weekly_email")
          .map((p) =>
            p.available && !p.required_plan ? (
              <AlertForm
                key={p.id}
                id={p.id}
                on={p.on}
                title={ALERT_NAMES[p.id] ?? p.id}
                detail={ALERT_DETAILS[p.id] ?? "Sent when it happens."}
              />
            ) : (
              <Line
                key={p.id}
                title={ALERT_NAMES[p.id] ?? p.id}
                detail={
                  !p.required_plan
                    ? "Not available yet."
                    : p.available
                      ? `Starts on the ${planName(p.required_plan)} plan.`
                      : `Not available yet. It will need the ${planName(p.required_plan)} plan.`
                }
              />
            ),
          )}
      </Card>
      <Card title="Billing emails">
        <Line
          title="Payment succeeded, payment failed, renewal reminder"
          detail={
            billing_always_on
              ? "Always sent on a paid plan, so you never miss a payment problem."
              : "Sent when you are on a paid plan."
          }
        >
          <span className="tag">Cannot be turned off</span>
        </Line>
      </Card>
    </>
  );
}

async function SecurityTab({ brands }: { brands: Reply<Brand[]> }) {
  const [security, providers] = await Promise.all([
    api<AccountSecurity>("GET", "/account/security"),
    enabledProviders(),
  ]);
  if (!security.ok) return <Failed message={security.problem.message} />;
  const { has_password, two_factor, sign_in_methods, sessions, activity } = security.data;
  const email = sign_in_methods.find((m) => m.email)?.email;
  const domain = brands.ok ? brands.data[0]?.domain : undefined;
  const deleteHint = domain ? `your website's domain (${domain})` : "your email address";
  return (
    <>
      <Card title="Sign-in">
        <Line
          title="Password"
          detail={
            has_password
              ? "Set. Reset links are sent by email."
              : "Not set. You sign in with Google or GitHub. Set one to also sign in with your email."
          }
        />
        <PasswordForm hasPassword={has_password} />
        {PROVIDERS.map((provider) => {
          const method = sign_in_methods.find((m) => m.provider === provider);
          const name = PROVIDER_NAMES[provider];
          return (
            <Line
              key={provider}
              title={`Continue with ${name}`}
              detail={
                method
                  ? `Connected${method.email ? ` as ${method.email}` : ""}`
                  : providers.includes(provider)
                    ? `Not connected. Sign in once with ${name}${email ? ` using ${email}` : ""} to connect it.`
                    : "Not available yet."
              }
            >
              {method && <span className="tag success">On</span>}
            </Line>
          );
        })}
        <Line
          title="Two-factor sign-in"
          detail={
            two_factor
              ? "Kyro asks for a code from your authenticator app each time you sign in."
              : "Optional. A code from an authenticator app, each time you sign in."
          }
        >
          {two_factor ? <span className="tag success">On</span> : <span className="tag">Off</span>}
        </Line>
        <TwoFactor on={two_factor} />
      </Card>
      <Card title="Sessions">
        {sessions.map((session) => (
          <Line
            key={session.id}
            title={session.current ? `This device · ${session.device}` : session.device}
            detail={
              session.current ? "Active now" : `Last active ${dateTime(session.last_active_at)}`
            }
          >
            <form action={endSession}>
              <input type="hidden" name="session" value={session.id} />
              <input type="hidden" name="current" value={String(session.current)} />
              <button type="submit" aria-label={`Sign out ${session.device}`}>
                Sign out
              </button>
            </form>
          </Line>
        ))}
        <Line title="Sign out everywhere" detail="Ends every session except this one.">
          <form action={endOtherSessions}>
            <button type="submit" disabled={!sessions.some((s) => !s.current)}>
              Sign out everywhere
            </button>
          </form>
        </Line>
      </Card>
      <Card title="Activity log">
        {activity.length === 0 ? (
          <p className="muted">No sign-ins or account changes in the last 90 days.</p>
        ) : (
          <div className="scroll compact">
            <table>
              <thead>
                <tr>
                  <th scope="col">When</th>
                  <th scope="col">Event</th>
                </tr>
              </thead>
              <tbody>
                {activity.map((entry, index) => (
                  <tr key={`${entry.at}-${index}`}>
                    <td>{dateTime(entry.at)}</td>
                    <td>{entry.event}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="muted">Sign-ins and account changes from the last 90 days.</p>
      </Card>
      <Card title="Your data">
        <p className="muted">
          Kyro stores your site content, the AI answers to your questions, and data from the Google
          accounts you connect. It never sells or shares it.
        </p>
        <Line
          title="Export my data"
          detail="Your brands, questions, answers, scores, drafts and invoices in one JSON file."
        >
          <a className="button" href="/settings/export" download>
            Export my data
          </a>
        </Line>
        <Line
          title="Delete account"
          detail="Removes everything for good and stops any paid plan at once. This cannot be undone."
        >
          <DeleteAccountForm hint={deleteHint} />
        </Line>
      </Card>
    </>
  );
}
