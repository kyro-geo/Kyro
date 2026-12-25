import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import {
  api,
  type Admin,
  type AdminSpend,
  type AdminUsers,
  type AuditEntry,
  type FailedJob,
  type Flag,
  type OpsAlert,
  type ProviderHealth,
  type Ticket,
} from "@/lib/api";
import { TicketText } from "@/components/ticket";
import { dateTime } from "@/lib/words";

import {
  answerTicket,
  closeTicket,
  grantCredits,
  removeSecondFactor,
  resolveAlert,
  retryJob,
  setFlag,
} from "./actions";
import styles from "./admin.module.css";

export const metadata: Metadata = { title: "Admin · Kyro", robots: { index: false } };

/** The team's console (CLAUDE.md Section 8, D-038). Anyone without an admin role gets 404. */

const TABS = [
  { id: "overview", name: "Overview" },
  { id: "users", name: "Users" },
  { id: "spend", name: "Spend" },
  { id: "jobs", name: "Failed jobs" },
  { id: "flags", name: "Feature flags" },
  { id: "audit", name: "Audit log" },
  { id: "tickets", name: "Support" },
] as const;
type Tab = (typeof TABS)[number]["id"];

const NOTICES: Record<string, string> = {
  done: "Done. The change is in the audit log.",
  not_failed: "That job is not failed any more, or was already retried.",
  no_second_factor: "This account has no two-factor sign-in any more.",
  ticket_closed: "That ticket is closed.",
  not_open: "That alert is already resolved.",
  queue_unavailable:
    "The job queue did not answer. A crawl was marked failed again; a probe stays queued. Retry later.",
  superseded: "A newer scan of this site exists, so this one is not retried.",
  already_scanning: "This site is being read already.",
  missing: "That item no longer exists. The list below is current.",
  key_reused: "That form was already used. Reload the page and try again.",
  invalid_input: "Check the numbers: 1 to 500 credits, and choose a reason.",
  failed: "That did not work. Try again in a moment.",
};
const FALLBACK = "That did not work. Try again in a moment.";

// The audit log takes fixed codes only, never free text (D-038).
const REASONS = [
  ["goodwill", "Goodwill"],
  ["outage", "Outage"],
  ["billing_error", "Billing error"],
  ["support_case", "Support case"],
  ["test", "Test"],
] as const;

const RANK = { viewer: 1, operator: 2, owner: 3 } as const;
/** Dollars: cents for caps and totals, four places where single calls cost fractions of a cent. */
const usd = (value: string | number, places = 2) => `$${Number(value).toFixed(places)}`;

export default async function AdminPage({ searchParams }: PageProps<"/admin">) {
  const me = await api<Admin>("GET", "/admin/me");
  if (!me.ok && me.status === 404) notFound();
  // Any other failure shows nothing of the console: it must not show that it exists.
  if (!me.ok) return <Failed message={me.problem.message} />;
  const params = await searchParams;
  const asked = typeof params.tab === "string" ? params.tab : "overview";
  const tab: Tab = TABS.some(({ id }) => id === asked) ? (asked as Tab) : "overview";
  const notice =
    typeof params.notice === "string" ? (NOTICES[params.notice] ?? FALLBACK) : undefined;
  const search = typeof params.search === "string" ? params.search.slice(0, 200) : "";
  const role = me.data.role;
  const can = (needed: keyof typeof RANK) => RANK[role] >= RANK[needed];

  return (
    <main className={styles.page}>
      <header className="row">
        <h1>Kyro admin</h1>
        <span className="tag push">{role}</span>
        <Link href="/dashboard">Back to the app</Link>
      </header>
      <p className="muted">
        Team only. Every change is checked on the server and written to the audit log. Data as of{" "}
        {dateTime(new Date().toISOString())}.
      </p>
      <nav className="tabs" aria-label="Admin sections">
        {TABS.map(({ id, name }) => (
          <Link key={id} href={`/admin?tab=${id}`} aria-current={id === tab ? "page" : undefined}>
            {name}
          </Link>
        ))}
      </nav>
      {notice && (
        <p className={params.notice === "done" ? "note info" : "note error"} role="status">
          {notice}
        </p>
      )}
      {tab === "overview" && <Overview canAct={can("operator")} />}
      {tab === "users" && <Users search={search} canGrant={can("owner")} />}
      {tab === "spend" && <Spend />}
      {tab === "jobs" && <Jobs canAct={can("operator")} />}
      {tab === "flags" && <Flags canAct={can("operator")} />}
      {tab === "audit" && <Audit />}
      {tab === "tickets" && <Tickets canAct={can("operator")} />}
    </main>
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

function Empty({ children }: { children: ReactNode }) {
  return <p className="muted">{children}</p>;
}

function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {head.map((name) => (
              <th key={name} scope="col">
                {name || <span className="hidden-text">Action</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

async function Overview({ canAct }: { canAct: boolean }) {
  const [alerts, providers, spend] = await Promise.all([
    api<OpsAlert[]>("GET", "/admin/alerts"),
    api<ProviderHealth[]>("GET", "/admin/providers"),
    api<AdminSpend>("GET", "/admin/spend?days=1"),
  ]);
  return (
    <>
      <Card title="Open alerts">
        {!alerts.ok ? (
          <Failed message={alerts.problem.message} />
        ) : alerts.data.length === 0 ? (
          <Empty>No open alerts.</Empty>
        ) : (
          <Table head={["Last seen", "Kind", "Message", "Times", ""]}>
            {alerts.data.map((alert) => (
              <tr key={alert.id}>
                <td>{dateTime(alert.last_at)}</td>
                <td>
                  {alert.kind}
                  {alert.key && <div className="muted">{alert.key}</div>}
                </td>
                <td>{alert.message}</td>
                <td>{alert.occurrences}</td>
                <td>
                  {canAct && (
                    <form action={resolveAlert}>
                      <input type="hidden" name="id" value={alert.id} />
                      <button type="submit" aria-label={`Resolve ${alert.kind} ${alert.key}`}>
                        Resolve
                      </button>
                    </form>
                  )}
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
      <Card title="Providers, last 24 hours">
        {!providers.ok ? (
          <Failed message={providers.problem.message} />
        ) : providers.data.length === 0 ? (
          <Empty>No provider has been called yet.</Empty>
        ) : (
          <Table head={["Provider", "Calls", "Failed", "Last error", "Last success", "State"]}>
            {providers.data.map((p) => (
              <tr key={p.provider}>
                <td>{p.provider}</td>
                <td>{p.calls}</td>
                <td>{p.failed}</td>
                <td>{p.last_error ?? "None"}</td>
                <td>{p.last_success_at ? dateTime(p.last_success_at) : "Never"}</td>
                <td>
                  <span className={`tag ${p.paused ? "error" : "success"}`}>
                    {p.paused ? "Paused by the guard" : "Working"}
                  </span>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
      <Card title="Spend today (UTC)">
        {!spend.ok ? (
          <Failed message={spend.problem.message} />
        ) : (
          <p>
            {usd(spend.data.today_spent_usd, 4)} spent and {usd(spend.data.today_reserved_usd, 4)}{" "}
            held, of a daily cap of {usd(spend.data.cap_total_usd)}. Each customer may use up to{" "}
            {usd(spend.data.cap_user_usd)} a day. From <code>spend_counters</code>.
          </p>
        )}
      </Card>
    </>
  );
}

async function Users({ search, canGrant }: { search: string; canGrant: boolean }) {
  const users = await api<AdminUsers>("GET", `/admin/users?search=${encodeURIComponent(search)}`);
  return (
    <Card title="Users">
      <form className={styles.inline} method="get" action="/admin">
        <input type="hidden" name="tab" value="users" />
        <div>
          <label htmlFor="search">Email contains</label>
          <input id="search" name="search" defaultValue={search} maxLength={200} />
        </div>
        <button type="submit">Search</button>
      </form>
      {!users.ok ? (
        <Failed message={users.problem.message} />
      ) : (
        <>
          <p className="muted">
            {users.data.total} accounts in all. Listed:{" "}
            {Object.entries(users.data.by_plan)
              .map(([plan, count]) => `${count} on ${plan}`)
              .join(", ") || "none"}
            .
          </p>
          {users.data.users.length === 0 ? (
            <Empty>No account matches.</Empty>
          ) : (
            <Table
              head={[
                "Email",
                "Plan",
                "Brands",
                "Credits",
                "Joined",
                ...(canGrant ? ["Grant credits"] : []),
              ]}
            >
              {users.data.users.map((user) => (
                <tr key={user.id}>
                  <td>
                    {user.email}
                    {!user.confirmed && <div className="muted">Not confirmed</div>}
                    {user.two_factor && <div className="muted">Two-factor sign-in on</div>}
                    {user.two_factor && canGrant && (
                      <details>
                        <summary>Lost phone</summary>
                        <form action={removeSecondFactor} className={styles.inline}>
                          <input type="hidden" name="user" value={user.id} />
                          <label>
                            <input type="checkbox" name="checked" required /> I checked who asks, as
                            the runbook says
                          </label>
                          <button type="submit">Turn off two-factor</button>
                        </form>
                      </details>
                    )}
                  </td>
                  <td>
                    {user.plan}
                    <div className="muted">{user.plan_source}</div>
                  </td>
                  <td>{user.brands}</td>
                  <td>{user.credits_left}</td>
                  <td>{dateTime(user.created_at)}</td>
                  {canGrant && (
                    <td>
                      <form action={grantCredits} className={styles.inline}>
                        <input type="hidden" name="user" value={user.id} />
                        {/* One key per form: a double click grants once. */}
                        <input type="hidden" name="key" value={crypto.randomUUID()} />
                        <label className="hidden-text" htmlFor={`credits-${user.id}`}>
                          Credits for {user.email}
                        </label>
                        <input
                          id={`credits-${user.id}`}
                          name="credits"
                          type="number"
                          min={1}
                          max={500}
                          placeholder="1–500"
                          required
                        />
                        <label className="hidden-text" htmlFor={`reason-${user.id}`}>
                          Reason
                        </label>
                        <select id={`reason-${user.id}`} name="reason" required defaultValue="">
                          <option value="" disabled>
                            Reason
                          </option>
                          {REASONS.map(([code, label]) => (
                            <option key={code} value={code}>
                              {label}
                            </option>
                          ))}
                        </select>
                        <button type="submit">Grant</button>
                      </form>
                    </td>
                  )}
                </tr>
              ))}
            </Table>
          )}
        </>
      )}
    </Card>
  );
}

async function Spend() {
  const spend = await api<AdminSpend>("GET", "/admin/spend?days=14");
  if (!spend.ok) return <Failed message={spend.problem.message} />;
  return (
    <>
      <Card title="By day and provider, last 14 days">
        {spend.data.by_day.length === 0 ? (
          <Empty>No paid calls in this period.</Empty>
        ) : (
          <Table head={["Day (UTC)", "Provider", "Calls", "Failed", "Cost"]}>
            {spend.data.by_day.map((row) => (
              <tr key={`${row.day}-${row.provider}`}>
                <td>{row.day}</td>
                <td>{row.provider}</td>
                <td>{row.calls}</td>
                <td>{row.failed}</td>
                <td>{usd(row.cost_usd, 4)}</td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
      <Card title="Top customers, last 14 days">
        {spend.data.by_customer.length === 0 ? (
          <Empty>No paid calls in this period.</Empty>
        ) : (
          <Table head={["Customer", "Calls", "Cost"]}>
            {spend.data.by_customer.map((row) => (
              <tr key={row.user_id ?? "none"}>
                <td>{row.email ?? "No single customer (shared work)"}</td>
                <td>{row.calls}</td>
                <td>{usd(row.cost_usd, 4)}</td>
              </tr>
            ))}
          </Table>
        )}
        <p className="muted">From llm_calls, by the day whose spend counters hold the money.</p>
      </Card>
    </>
  );
}

async function Jobs({ canAct }: { canAct: boolean }) {
  const jobs = await api<FailedJob[]>("GET", "/admin/jobs/failed");
  return (
    <Card title="Failed in the last 7 days">
      {!jobs.ok ? (
        <Failed message={jobs.problem.message} />
      ) : jobs.data.length === 0 ? (
        <Empty>No failed crawls or probes.</Empty>
      ) : (
        <Table head={["When", "Kind", "Site", "Error", ""]}>
          {jobs.data.map((job) => (
            <tr key={job.id}>
              <td>{dateTime(job.at)}</td>
              <td>{job.kind}</td>
              <td>{job.domain}</td>
              <td>{job.error_code ?? "None"}</td>
              <td>
                {canAct && (
                  <form action={retryJob}>
                    <input type="hidden" name="kind" value={job.kind} />
                    <input type="hidden" name="id" value={job.id} />
                    <button type="submit" aria-label={`Retry ${job.kind} for ${job.domain}`}>
                      Retry
                    </button>
                  </form>
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}
      <p className="muted">A retried probe is a paid call; the spend caps still apply.</p>
    </Card>
  );
}

async function Flags({ canAct }: { canAct: boolean }) {
  const flags = await api<Flag[]>("GET", "/admin/flags");
  return (
    <Card title="Feature flags">
      {!flags.ok ? (
        <Failed message={flags.problem.message} />
      ) : flags.data.length === 0 ? (
        <Empty>No flags yet. A flag arrives in a migration with the code that reads it.</Empty>
      ) : (
        flags.data.map((flag) => (
          <div key={flag.key} className={styles.line}>
            <div>
              <strong>{flag.key}</strong>
              <div className="muted">
                {flag.description} Changed {dateTime(flag.updated_at)}.
              </div>
            </div>
            <span className={`tag ${flag.enabled ? "success" : ""}`}>
              {flag.enabled ? "On" : "Off"}
            </span>
            {canAct && (
              <form action={setFlag}>
                <input type="hidden" name="key" value={flag.key} />
                <input type="hidden" name="enabled" value={String(!flag.enabled)} />
                <button
                  type="submit"
                  aria-label={`${flag.enabled ? "Turn off" : "Turn on"} ${flag.key}`}
                >
                  {flag.enabled ? "Turn off" : "Turn on"}
                </button>
              </form>
            )}
          </div>
        ))
      )}
    </Card>
  );
}

async function Audit() {
  const entries = await api<AuditEntry[]>("GET", "/admin/audit");
  return (
    <Card title="Audit log, newest 100">
      {!entries.ok ? (
        <Failed message={entries.problem.message} />
      ) : entries.data.length === 0 ? (
        <Empty>Nothing recorded yet.</Empty>
      ) : (
        <Table head={["When", "Who", "Action", "Target", "Detail"]}>
          {entries.data.map((entry) => (
            <tr key={entry.id}>
              <td>{dateTime(entry.created_at)}</td>
              <td>{entry.actor_email ?? (entry.actor_id ? "Deleted account" : "System")}</td>
              <td>{entry.action}</td>
              <td>
                {entry.target_type}
                <div className="muted">{entry.target_id}</div>
              </td>
              <td>
                <code>{JSON.stringify(entry.detail)}</code>
              </td>
            </tr>
          ))}
        </Table>
      )}
    </Card>
  );
}

async function Tickets({ canAct }: { canAct: boolean }) {
  const tickets = await api<Ticket[]>("GET", "/admin/tickets");
  if (!tickets.ok)
    return (
      <Card title="Support tickets">
        <Failed message={tickets.problem.message} />
      </Card>
    );
  const waiting = tickets.data.filter((ticket) => ticket.status === "open").length;
  return (
    <Card title="Support tickets">
      <p className="muted">
        {tickets.data.length === 0
          ? "No tickets. Customers open them on the Help page."
          : `${waiting} waiting for an answer, ${tickets.data.length - waiting} answered. The customer gets an email that says there is an answer, not the answer itself.`}
      </p>
      {tickets.data.map((ticket) => (
        <article key={ticket.id} className="card stack" aria-label={`Ticket: ${ticket.question}`}>
          <p className="muted">
            {ticket.email ?? "Deleted account"} · {dateTime(ticket.created_at)} ·{" "}
            <span className={`tag ${ticket.status === "open" ? "warning" : "success"}`}>
              {ticket.status}
            </span>
            {ticket.by_assistant && " · passed on by the assistant"}
          </p>
          <TicketText question={ticket.question} messages={ticket.messages} me="team" />
          {canAct && (
            <>
              <form action={answerTicket} className="stack">
                <input type="hidden" name="id" value={ticket.id} />
                <label htmlFor={`answer-${ticket.id}`}>Your answer</label>
                <textarea
                  id={`answer-${ticket.id}`}
                  name="body"
                  rows={3}
                  required
                  maxLength={5000}
                />
                <div className="row">
                  <button className="primary">Send answer</button>
                </div>
              </form>
              <form action={closeTicket}>
                <input type="hidden" name="id" value={ticket.id} />
                <button>Close ticket</button>
              </form>
            </>
          )}
        </article>
      ))}
    </Card>
  );
}
