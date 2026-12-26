import type { ReactNode } from "react";

import { LockedButton } from "@/components/locks";
import {
  api,
  type Brand,
  type GitHubStatus,
  type GoogleChoices,
  type GoogleStatus,
  type Reply,
} from "@/lib/api";
import { connectionsAt, type Place } from "@/lib/connections";
import type { Lock } from "@/lib/locks";
import { date } from "@/lib/words";

import {
  chooseGitHub,
  chooseGoogle,
  disconnectGitHub,
  disconnectGoogle,
  startGitHub,
  startGoogle,
} from "./actions";
import { OpenLine } from "./open-line";
import styles from "./settings.module.css";

/** The connections of one brand, for Settings and for the Connections step of setup (D-125). */

export function Line({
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

const Hidden = ({ brand, place }: { brand: Brand; place: Place }) => (
  <>
    <input type="hidden" name="brand" value={brand.id} />
    <input type="hidden" name="from" value={place} />
  </>
);

const Failed = ({ message }: { message: string }) => (
  <p className="note error" role="alert">
    {message}
  </p>
);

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

const ABOUT_GITHUB = "Open pull requests with fixes. Pull requests only, never merges.";

/** On a plan without them: what each connection is for, and the plan it needs. */
export const GoogleLocked = ({ lock }: { lock: Lock }) =>
  PRODUCTS.map((product) => (
    <Line key={product.id} title={product.name} detail={product.about}>
      <LockedButton lock={lock}>{product.connect}</LockedButton>
    </Line>
  ));

export const GitHubLocked = ({ lock }: { lock: Lock }) => (
  <Line title="GitHub" detail={ABOUT_GITHUB}>
    <LockedButton lock={lock}>Connect GitHub</LockedButton>
  </Line>
);

/**
 * GitHub for one brand (D-065): connect through the Kyro GitHub App, then choose one repository
 * the customer's own GitHub account can push to.
 */
export async function GitHubBrand({
  brand,
  status,
  titled = false,
  place = "settings",
  signedIn = false,
}: {
  brand: Brand;
  status: Reply<GitHubStatus> | undefined;
  titled?: boolean;
  place?: Place;
  /** They sign in to Kyro with GitHub, so only the repository is missing. */
  signedIn?: boolean;
}) {
  const title = titled ? `GitHub · ${brand.name ?? brand.domain}` : "GitHub";
  if (!status?.ok) return <Failed message="Your GitHub connection could not be loaded." />;
  const { available, connected, repository } = status.data;
  const hidden = <Hidden brand={brand} place={place} />;
  if (!available)
    return (
      <Line title={title} detail={`${ABOUT_GITHUB} Not set up on this Kyro server yet.`}>
        <span className="tag">Not available yet</span>
      </Line>
    );
  if (!connected)
    return (
      <Line
        title={title}
        detail={
          signedIn
            ? `You sign in with GitHub, so only your site’s repository is missing. ${ABOUT_GITHUB}`
            : ABOUT_GITHUB
        }
      >
        <form action={startGitHub}>
          {hidden}
          <button className="button">{signedIn ? "Choose repository" : "Connect GitHub"}</button>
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
          repository
            ? `Connected · repository ${repository} · pull requests only, never merges`
            : "Choose the repository of your site."
        }
      >
        {repository && <span className="tag success">Connected</span>}
        <form action={startGitHub}>
          {hidden}
          <button className="button">Choose repositories</button>
        </form>
        <form action={disconnectGitHub}>
          {hidden}
          <button className="button" aria-label="Disconnect GitHub">
            Disconnect
          </button>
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

export async function GoogleBrand({
  brand,
  status,
  titled = false,
  choose = false,
  place = "settings",
}: {
  brand: Brand;
  status: Reply<GoogleStatus> | undefined;
  titled?: boolean;
  choose?: boolean;
  place?: Place;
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
        <Hidden brand={brand} place={place} />
        <button type="submit">{text}</button>
      </form>
    ) : (
      <span className="tag">Not switched on yet</span>
    );
  // One Google sign-in serves both, so it ends for both.
  const disconnect = (
    <form action={disconnectGoogle}>
      <Hidden brand={brand} place={place} />
      <p>
        Search Console and Analytics share one Google sign-in, so this disconnects both. Kyro
        deletes its access at once. Imported history stays unless you tick the box.
      </p>
      <label className={styles.tick}>
        <input type="checkbox" name="delete_data" /> Also delete the imported Google data
      </label>
      <button type="submit">Disconnect Google</button>
    </form>
  );
  // A connection that waits for a choice or a new sign-in has no row button to end it.
  const loose = connections.some((c) => c.status !== "active");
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
              <a className="button" href={`${connectionsAt(place)}&choose=${brand.id}`}>
                Change property
              </a>
            </>
          );
          if (!(choose && options))
            return (
              <OpenLine
                key={product.id}
                title={`${product.name}${label}`}
                detail={detail}
                before={action}
                label="Disconnect"
              >
                {disconnect}
              </OpenLine>
            );
        }
        const showChoice = found && (found.status === "choose_property" || (choose && found));
        return (
          <Line key={product.id} title={`${product.name}${label}`} detail={detail}>
            {showChoice && options ? (
              <form action={chooseGoogle} className="row">
                <Hidden brand={brand} place={place} />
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
      {loose && (
        <OpenLine
          title={`Disconnect Google${label}`}
          detail="Ends Kyro’s access to both."
          label="Disconnect"
        >
          {disconnect}
        </OpenLine>
      )}
    </>
  );
}
