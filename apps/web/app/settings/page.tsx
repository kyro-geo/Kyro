import Link from "next/link";
import type { Metadata } from "next";
import type { ReactNode } from "react";

import { Icon } from "@/components/icon";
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
  type GoogleStatus,
  type Notifications,
  type SiteReadiness,
  type Usage,
} from "@/lib/api";
import { switchBrand } from "@/app/brands/actions";
import { chooseBrand } from "@/lib/brand";
import { CONNECTION_FAILURES, CONNECTION_NOTICES } from "@/lib/connections";
import { lockFor, type Lock } from "@/lib/locks";
import { PROVIDER_NAMES, PROVIDERS } from "@/lib/providers";
import { enabledProviders } from "@/lib/sign-in-options";
import { countries, dateTime } from "@/lib/words";

import { endOtherSessions, endSession } from "./actions";
import { GitHubBrand, GitHubLocked, GoogleBrand, GoogleLocked, Line } from "./connections";
import { BILLING_FAILURES, BILLING_NOTICES, BillingTab, UsageTab } from "./billing";
import {
  DeleteAccountForm,
  DeleteBrandForm,
  PasswordForm,
  ProfileForm,
  AlertForm,
  WeeklyEmailForm,
} from "./forms";
import { OpenLine } from "./open-line";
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
  ...CONNECTION_NOTICES,
  "brand-deleted": "The brand is deleted. Its Google and GitHub connections have ended.",
};
const FAILURES = new Set(["failed", ...CONNECTION_FAILURES]);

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
      {tab === "brands" && (
        <BrandsTab
          current={current}
          catalog={catalog}
          weekly={rights.ok && rights.data.plan.id !== "free"}
        />
      )}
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
      {tab === "usage" && <UsageSection rights={rights} catalog={catalog} current={current} />}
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

async function ProfileTab() {
  const profile = await api<AccountProfile>("GET", "/account/profile");
  if (!profile.ok) return <Failed message={profile.problem.message} />;
  return (
    <Card title="Profile">
      <ProfileForm profile={profile.data} countries={countries} />
    </Card>
  );
}

async function BrandsTab({
  current,
  catalog,
  weekly,
}: {
  /** Free questions are asked once, not every week. */
  weekly: boolean;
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
    <section className="card" aria-label="Brands">
      <div className={styles.limit}>
        <div>
          <h2>Brands</h2>
          <p className="muted">
            {limit === 1
              ? `Your plan covers one brand.${most && (most.limits.brands ?? 0) > 1 ? ` ${most.name} covers up to ${most.limits.brands} brands in one account.` : ""}`
              : `Your brands share ${questions.limit ?? "unlimited"} tracked questions and one credit balance; each brand has its own questions, competitors, scores and connections.`}
          </p>
        </div>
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
                        ? weekly
                          ? "Measured weekly"
                          : "Measured"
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
      <div className={`row ${styles.add}`}>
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
                <Icon name="lock" size={15} /> Add brand
              </a>
            ) : (
              <button type="button" disabled>
                <Icon name="lock" size={15} /> Add brand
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
    </section>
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

async function UsageSection({
  rights,
  catalog,
  current,
}: {
  rights: Reply<AccountRights>;
  catalog: Reply<Catalog>;
  current: Brand | undefined;
}) {
  const [usage, billing, readiness] = await Promise.all([
    api<Usage>("GET", "/account/usage"),
    api<Billing>("GET", "/billing"),
    current ? api<SiteReadiness>("GET", `/brands/${current.id}/readiness`) : null,
  ]);
  if (!usage.ok) return <Failed message={usage.problem.message} />;
  return (
    <UsageTab
      usage={usage.data}
      catalog={catalog.ok ? catalog.data : null}
      billing={billing.ok ? billing.data : null}
      plan={rights.ok ? rights.data.plan.name : ""}
      pagesRead={readiness?.ok ? readiness.data.pages_read : null}
    />
  );
}

type Reply<T> = Awaited<ReturnType<typeof api<T>>>;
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
        {google && <GoogleLocked lock={google} />}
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
          <GitHubLocked lock={github} />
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

const ALERT_NAMES: Record<string, string> = {
  pdf_report: "PDF report",
  alert_real_change: "A real change was detected",
  alert_fix_verified: "A fix was verified",
  alert_new_competitor_page: "New competitor page",
  alert_broken_connection: "A connection broke",
  alert_usage_limit: "Usage is near a limit",
};

const ALERT_DETAILS: Record<string, string> = {
  pdf_report: "On the 1st of each month: a link to the report, which you save as a PDF.",
  alert_real_change: "Only when the new range no longer overlaps the last one.",
  alert_fix_verified: "When a later measurement shows a result for a fix.",
  alert_new_competitor_page: "From the daily sitemap check.",
  alert_broken_connection: "Google or GitHub needs reconnecting.",
  alert_usage_limit: "At 80% of your credits, questions or drafts.",
};

const WEEKLY =
  "Score, changes and top fixes every Monday. Says “No visible change yet” when nothing moved.";

/** The plan a switch needs, as a link to it. */
const PlanTag = ({ name }: { name: string }) => (
  <a className="tag" href="/settings?tab=billing">
    <Icon name="lock" size={14} /> {name}
  </a>
);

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
  const row = (p: (typeof preferences)[number]) => {
    const title = ALERT_NAMES[p.id] ?? p.id;
    const detail = ALERT_DETAILS[p.id] ?? "Sent when it happens.";
    if (p.available && !p.required_plan)
      return <AlertForm key={p.id} id={p.id} on={p.on} title={title} detail={detail} />;
    return (
      <Line key={p.id} title={title} detail={p.available ? detail : `Not available yet. ${detail}`}>
        {p.required_plan && <PlanTag name={planName(p.required_plan)} />}
      </Line>
    );
  };
  return (
    <>
      {undeliverable && (
        <p className="note error" role="alert">
          {undeliverable === "bounced"
            ? "Emails to your address bounced, so Kyro stopped sending them (billing emails excepted). Change your email address in Profile to start again."
            : "Your address marked a Kyro email as spam, so Kyro stopped sending them (billing emails excepted). Change your email address in Profile to start again."}
        </p>
      )}
      <Card title="Reports">
        {weeklyLock ? (
          <Line title="Weekly email" detail={WEEKLY}>
            <PlanTag name={weeklyLock.name ?? "Upgrade"} />
          </Line>
        ) : weekly?.available ? (
          <WeeklyEmailForm on={weekly.on} />
        ) : (
          <Line
            title="Weekly email"
            detail="Not available yet. When it starts, it is on by default."
          />
        )}
        {preferences.filter((p) => p.id === "pdf_report").map(row)}
      </Card>
      <Card title="Alerts">
        {preferences.filter((p) => p.id !== "weekly_email" && p.id !== "pdf_report").map(row)}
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
          <span className="tag">Always on</span>
        </Line>
        <p className="muted">
          Every other email has a one-click unsubscribe link. Billing emails are always sent.
        </p>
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
        <OpenLine
          title="Password"
          detail={
            has_password
              ? "Set. Reset links are sent by email."
              : "Not set. You sign in with Google or GitHub. Set one to also sign in with your email."
          }
          label={has_password ? "Change password" : "Set a password"}
        >
          <PasswordForm hasPassword={has_password} />
        </OpenLine>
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
        <TwoFactor on={two_factor} />
      </Card>
      <Card title="Sessions">
        {sessions.map((session) => (
          <Line
            key={session.id}
            title={session.current ? "This device" : session.device}
            detail={
              session.current
                ? `${session.device} · active now`
                : `Last active ${dateTime(session.last_active_at)}`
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
            Export
          </a>
        </Line>
        <OpenLine
          title="Delete account"
          detail="Removes everything for good and stops any paid plan at once. This cannot be undone."
          label="Delete account"
          danger
        >
          <DeleteAccountForm hint={deleteHint} />
        </OpenLine>
      </Card>
    </>
  );
}
