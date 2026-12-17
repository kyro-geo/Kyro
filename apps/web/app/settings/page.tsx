import type { Metadata } from "next";
import type { ReactNode } from "react";

import { LockedButton, LockedCard } from "@/components/locks";
import { Shell } from "@/components/shell";
import {
  api,
  type AccountProfile,
  type AccountRights,
  type AccountSecurity,
  type Brand,
  type Catalog,
} from "@/lib/api";
import { lockFor, type Lock } from "@/lib/locks";
import { PROVIDER_NAMES, PROVIDERS } from "@/lib/providers";
import { enabledProviders } from "@/lib/sign-in-options";
import { countries, dateTime } from "@/lib/words";

import { endOtherSessions, endSession } from "./actions";
import { EmailForm, PasswordForm, ProfileForm } from "./forms";
import styles from "./settings.module.css";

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
};

export default async function SettingsPage({ searchParams }: PageProps<"/settings">) {
  const { tab: asked, notice } = await searchParams;
  const tab: Tab = TABS.find((t) => t.id === asked)?.id ?? "profile";
  const [brands, rights, catalog] = await Promise.all([
    api<Brand[]>("GET", "/brands"),
    api<AccountRights>("GET", "/account/entitlements"),
    api<Catalog>("GET", "/plans"),
  ]);
  const lock = (feature: string): Lock | null =>
    rights.ok && catalog.ok ? lockFor(catalog.data.plans, rights.data.features, feature) : null;
  const message = typeof notice === "string" ? NOTICES[notice] : undefined;
  return (
    <Shell brand={brands.ok ? brands.data[0] : undefined} current="settings">
      <div>
        <h1>Settings</h1>
        <p className="muted">
          Profile, brands, plan, usage, connections, notifications and security
        </p>
      </div>
      <nav className={styles.tabs} aria-label="Settings">
        {TABS.map((t) => (
          <a
            key={t.id}
            href={`/settings?tab=${t.id}`}
            aria-current={t.id === tab ? "page" : undefined}
          >
            {t.name}
          </a>
        ))}
      </nav>
      {message && (
        <p className={notice === "failed" ? "note error" : "note info"} role="status">
          {message}
        </p>
      )}
      {tab === "profile" && <ProfileTab />}
      {tab === "brands" && <BrandsTab brands={brands} rights={rights} catalog={catalog} />}
      {tab === "billing" && <BillingTab rights={rights} />}
      {tab === "usage" && <Later title="Plan usage" phase="the billing update (Phase 8)" />}
      {tab === "connections" && <ConnectionsTab lock={lock} />}
      {tab === "notifications" && <NotificationsTab lock={lock} />}
      {tab === "security" && <SecurityTab />}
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

/** A part that exists in the design but is not built yet: said plainly, with no sample data. */
function Later({ title, phase }: { title: string; phase: string }) {
  return (
    <Card title={title}>
      <p className="muted">Not available yet. It arrives with {phase}.</p>
    </Card>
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

function BrandsTab({
  brands,
  rights,
  catalog,
}: {
  brands: Awaited<ReturnType<typeof api<Brand[]>>>;
  rights: Awaited<ReturnType<typeof api<AccountRights>>>;
  catalog: Awaited<ReturnType<typeof api<Catalog>>>;
}) {
  if (!brands.ok) return <Failed message={brands.problem.message} />;
  const limit = rights.ok ? rights.data.limits.brands : null;
  // The plan with the most brands, from the plans configuration.
  const most = catalog.ok
    ? catalog.data.plans.reduce<Catalog["plans"][number] | undefined>(
        (best, plan) => ((plan.limits.brands ?? 0) > (best?.limits.brands ?? 0) ? plan : best),
        undefined,
      )
    : undefined;
  return (
    <Card title="Brands">
      <p className="muted">
        {limit === 1
          ? `Your plan covers one brand.${most && (most.limits.brands ?? 0) > 1 ? ` ${most.name} covers up to ${most.limits.brands} brands in one account.` : ""}`
          : "Each brand has its own questions, scores and connections."}{" "}
        {limit !== null && limit !== undefined && (
          <span className="tag">
            {brands.data.length} of {limit}
          </span>
        )}
      </p>
      {brands.data.length === 0 ? (
        <p>
          No brand yet. <a href="/setup">Add your website</a>.
        </p>
      ) : (
        brands.data.map((brand) => (
          <Line key={brand.id} title={brand.name ?? brand.domain} detail={brand.domain}>
            <span className={brand.status === "active" ? "tag success" : "tag warning"}>
              {brand.status === "active" ? "Active" : "Setting up"}
            </span>
          </Line>
        ))
      )}
      <p className="muted">Switching and deleting brands arrives with Agency brands (Phase 12).</p>
    </Card>
  );
}

function BillingTab({ rights }: { rights: Awaited<ReturnType<typeof api<AccountRights>>> }) {
  if (!rights.ok) return <Failed message={rights.problem.message} />;
  const { plan, source, trial_ends_at, cycle_end } = rights.data;
  const status =
    source === "trial" && trial_ends_at
      ? `Trial until ${dateTime(trial_ends_at)}. Then Free, unless you choose a plan. Your data is kept.`
      : source === "grace"
        ? // 7 days: GRACE in apps/api/kyro_api/entitlements.py (BR-52).
          "Payment is overdue. Your plan stays for 7 days while the payment is retried."
        : plan.id === "free"
          ? "Free forever. Your data and history are kept."
          : `Current period ends ${dateTime(cycle_end)}.`;
  return (
    <>
      <Card title="Current plan">
        <p>
          <strong>{plan.name}</strong>
        </p>
        <p className="muted">{status}</p>
      </Card>
      <Later title="Plans, add-ons and invoices" phase="payments (Phase 8)" />
    </>
  );
}

function ConnectionsTab({ lock }: { lock: (feature: string) => Lock | null }) {
  const google = lock("google_data");
  const github = lock("improve_fixes");
  const row = (title: string, detail: string, locked: Lock | null, label: string) => (
    <Line title={title} detail={detail}>
      {locked ? (
        <LockedButton lock={locked}>{label}</LockedButton>
      ) : (
        <span className="tag">Not available yet</span>
      )}
    </Line>
  );
  return (
    <Card title="Connections">
      <p className="muted">
        Numbers from these accounts are tagged “Your accounts”. Google access is read-only; GitHub
        uses the minimum scopes.
      </p>
      {row(
        "Google Search Console",
        "Clicks, impressions and keyword positions. Read-only.",
        google,
        "Connect Search Console",
      )}
      {row(
        "Google Analytics 4",
        "AI visits, channels and countries. Read-only.",
        google,
        "Connect Analytics",
      )}
      {row(
        "GitHub",
        "Open pull requests with fixes. Pull requests only, never merges.",
        github,
        "Connect GitHub",
      )}
      <p className="muted">Google arrives in Phase 4 and GitHub in Phase 6.</p>
    </Card>
  );
}

function NotificationsTab({ lock }: { lock: (feature: string) => Lock | null }) {
  const weekly = lock("weekly_email");
  const pdf = lock("pdf_report");
  return (
    <>
      {weekly ? (
        <LockedCard title="Weekly email" lock={weekly}>
          Score, changes and top fixes every week. Says “No visible change yet” when nothing moved.
        </LockedCard>
      ) : (
        <Later title="Weekly email" phase="the weekly email (Phase 9)" />
      )}
      {pdf ? (
        <LockedCard title="PDF report" lock={pdf}>
          A monthly PDF of your results.
        </LockedCard>
      ) : (
        <Later title="PDF report" phase="PDF reports" />
      )}
      <Card title="Billing emails">
        <Line
          title="Payment succeeded, payment failed, renewal reminder"
          detail="Payment receipts and failed-payment warnings. They arrive with payments (Phase 8)."
        >
          <span className="tag">Cannot be turned off</span>
        </Line>
      </Card>
    </>
  );
}

async function SecurityTab() {
  const [security, providers] = await Promise.all([
    api<AccountSecurity>("GET", "/account/security"),
    enabledProviders(),
  ]);
  if (!security.ok) return <Failed message={security.problem.message} />;
  const { has_password, sign_in_methods, sessions, activity } = security.data;
  const email = sign_in_methods.find((m) => m.email)?.email;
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
        <Line title="Two-factor sign-in" detail="Optional. A code from an authenticator app.">
          <span className="tag">Not available yet</span>
        </Line>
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
          <div className={styles.scroll}>
            <table className={styles.table}>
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
          detail="Your brands, questions, answers, scores and drafts in one file."
        >
          <span className="tag">Not available yet</span>
        </Line>
        <Line title="Delete account" detail="Removes everything for good. This cannot be undone.">
          <span className="tag">Not available yet</span>
        </Line>
        <p className="muted">Export and deletion arrive with the account update (Phase 8).</p>
      </Card>
    </>
  );
}
