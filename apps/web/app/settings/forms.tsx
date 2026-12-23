"use client";

import { useActionState } from "react";

import { deleteBrand } from "@/app/brands/actions";
import type { AccountProfile } from "@/lib/api";
import type { Country } from "@/lib/words";

import {
  changeEmail,
  changePassword,
  deleteAccount,
  saveAlert,
  saveNotifications,
  saveProfile,
  type SettingsState,
} from "./actions";
import styles from "./settings.module.css";

// The most used zones first; the saved one is always offered.
const ZONES = [
  "Asia/Karachi",
  "Asia/Dubai",
  "Asia/Riyadh",
  "Europe/London",
  "America/New_York",
  "America/Chicago",
  "America/Los_Angeles",
  "Australia/Sydney",
  "UTC",
];
const LANGUAGES = [
  { id: "en", name: "English" },
  { id: "ur", name: "Urdu" },
  { id: "ur_latn", name: "Roman Urdu" },
];

function Outcome({ state }: { state: SettingsState }) {
  if (state.error)
    return (
      <p className="note error" role="alert">
        {state.error}
      </p>
    );
  if (state.done)
    return (
      <p className="note info" role="status">
        {state.done}
      </p>
    );
  return null;
}

/** `countries` comes from the server: Node and the browser name some countries differently. */
export function ProfileForm({
  profile,
  countries,
}: {
  profile: AccountProfile;
  countries: Country[];
}) {
  const [state, action, pending] = useActionState(saveProfile, {});
  const zones = ZONES.includes(profile.timezone) ? ZONES : [profile.timezone, ...ZONES];
  return (
    <form action={action}>
      <div className={styles.fields}>
        <div>
          <label htmlFor="display_name">Full name</label>
          <input
            id="display_name"
            name="display_name"
            defaultValue={profile.display_name ?? ""}
            maxLength={200}
            autoComplete="name"
          />
        </div>
        <div>
          <label htmlFor="company">Company</label>
          <input
            id="company"
            name="company"
            defaultValue={profile.company ?? ""}
            maxLength={200}
            autoComplete="organization"
          />
        </div>
        <div>
          <label htmlFor="country">Country</label>
          <select id="country" name="country" defaultValue={profile.country ?? ""}>
            <option value="">Not set</option>
            {countries.map((country) => (
              <option key={country.code} value={country.code}>
                {country.name}
              </option>
            ))}
          </select>
          <p className="muted">
            Sets your default currency: {profile.currency}. Pakistan uses PKR; other countries use
            USD.
          </p>
        </div>
        <div>
          <label htmlFor="timezone">Time zone</label>
          <select id="timezone" name="timezone" defaultValue={profile.timezone}>
            {zones.map((zone) => (
              <option key={zone}>{zone}</option>
            ))}
          </select>
          <p className="muted">Weeks and dates are shown in this time zone.</p>
        </div>
        <div>
          <label htmlFor="language">Language</label>
          <select id="language" name="language" defaultValue={profile.language}>
            {LANGUAGES.map((language) => (
              <option key={language.id} value={language.id}>
                {language.name}
              </option>
            ))}
          </select>
          <p className="muted">For emails and reports. Drafts choose their own language.</p>
        </div>
      </div>
      <Outcome state={state} />
      <button className="primary" type="submit" disabled={pending}>
        {pending ? "Saving…" : "Save changes"}
      </button>
    </form>
  );
}

export function EmailForm({ email }: { email: string }) {
  const [state, action, pending] = useActionState(changeEmail, {});
  return (
    <form action={action}>
      <label htmlFor="email">Email</label>
      <div className="row">
        <input
          id="email"
          name="email"
          type="email"
          defaultValue={email}
          maxLength={254}
          autoComplete="email"
          aria-describedby="email-hint"
          required
        />
        <button type="submit" disabled={pending}>
          {pending ? "Sending…" : "Change email"}
        </button>
      </div>
      <p id="email-hint" className="muted">
        Changing it sends a verification link to the new address. The old one stays active until you
        confirm.
      </p>
      <Outcome state={state} />
    </form>
  );
}

export function PasswordForm({ hasPassword }: { hasPassword: boolean }) {
  const [state, action, pending] = useActionState(changePassword, {});
  return (
    <form action={action} className={styles.fields}>
      <div>
        <label htmlFor="password">{hasPassword ? "New password" : "Password"}</label>
        <input
          id="password"
          name="password"
          type="password"
          minLength={10}
          maxLength={72}
          autoComplete="new-password"
          required
        />
      </div>
      <div>
        <label htmlFor="confirm">Type it again</label>
        <input
          id="confirm"
          name="confirm"
          type="password"
          minLength={10}
          maxLength={72}
          autoComplete="new-password"
          required
        />
      </div>
      <Outcome state={state} />
      <div>
        <button type="submit" disabled={pending}>
          {pending ? "Saving…" : hasPassword ? "Change password" : "Set a password"}
        </button>
      </div>
    </form>
  );
}

/** FR-10.19: permanent, so the domain (or the email without a brand) is typed to confirm. */
export function DeleteAccountForm({ hint }: { hint: string }) {
  const [state, action, pending] = useActionState(deleteAccount, {});
  return (
    <form action={action}>
      <label htmlFor="delete-confirm">Type {hint} to confirm</label>
      <input id="delete-confirm" name="confirm" autoComplete="off" required />
      <Outcome state={state} />
      <button className="button" type="submit" disabled={pending}>
        {pending ? "Deleting…" : "Delete my account for good"}
      </button>
    </form>
  );
}

/** Delete one brand after typing its domain (FR-10.13, FT-113). The server checks the domain. */
export function DeleteBrandForm({
  brand,
  domain,
  name,
}: {
  brand: string;
  domain: string;
  name: string;
}) {
  const [state, action, pending] = useActionState(deleteBrand, {});
  const id = `delete-${brand}`;
  return (
    <details>
      <summary>Delete</summary>
      <form action={action} className="note error">
        <p>
          Deleting {name} removes it from your account, frees its questions and ends its Google and
          GitHub connections. Its imported Google data is deleted now; its other history is deleted
          on the retention schedule.
        </p>
        <input type="hidden" name="brand" value={brand} />
        <label htmlFor={id}>
          Type <b>{domain}</b> to confirm
        </label>
        <input id={id} name="domain" autoComplete="off" required />
        <Outcome state={state} />
        <button className="button" type="submit" disabled={pending}>
          {pending ? "Deleting…" : "Delete brand"}
        </button>
      </form>
    </details>
  );
}

/** The weekly email switch (FR-10.18, FT-118). */
export function AlertForm({ id, on, title }: { id: string; on: boolean; title: string }) {
  const [state, action, pending] = useActionState(saveAlert, {});
  return (
    <form action={action} className={styles.fields}>
      <input type="hidden" name="id" value={id} />
      <label>
        <input type="checkbox" name="on" defaultChecked={on} />
        Email me: {title.toLowerCase()}
      </label>
      <button type="submit" disabled={pending}>
        {pending ? "Saving…" : "Save"}
      </button>
      <Outcome state={state} />
    </form>
  );
}

export function WeeklyEmailForm({ on }: { on: boolean }) {
  const [state, action, pending] = useActionState(saveNotifications, {});
  return (
    <form action={action} className={styles.fields}>
      <label>
        <input type="checkbox" name="weekly_email" defaultChecked={on} />
        Send me the weekly email
      </label>
      <button type="submit" disabled={pending}>
        {pending ? "Saving…" : "Save"}
      </button>
      <Outcome state={state} />
    </form>
  );
}
