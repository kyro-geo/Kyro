/**
 * The address a visitor typed into "Analyze my website" (FR-9.3), carried from the landing page
 * through sign-up and the confirmation link to setup, where it pre-fills the website box. Only a
 * plain host name survives, so nothing else can ride along in the links. Setup checks it again.
 */
const HOST = /^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;

export function siteHint(value: unknown): string | undefined {
  if (typeof value !== "string" || value.length > 2048) return undefined;
  const text = value.trim().toLowerCase();
  if (!text) return undefined;
  let host: string;
  try {
    host = new URL(/^https?:\/\//.test(text) ? text : `https://${text}`).hostname;
  } catch {
    return undefined;
  }
  host = host.replace(/^www\./, "");
  return HOST.test(host) ? host : undefined;
}
