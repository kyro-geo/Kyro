/** Google and GitHub sign-in (FR-10.1). Each is shown only when the sign-in service has it on. */
export const PROVIDERS = ["google", "github"] as const;
export type Provider = (typeof PROVIDERS)[number];

export const PROVIDER_NAMES: Record<Provider, string> = { google: "Google", github: "GitHub" };

export function isProvider(value: unknown): value is Provider {
  return typeof value === "string" && (PROVIDERS as readonly string[]).includes(value);
}

/** Reads the `external` map of the sign-in service's /settings answer. Anything odd means off. */
export function enabledFrom(settings: unknown): Provider[] {
  if (typeof settings !== "object" || settings === null) return [];
  const external = (settings as { external?: unknown }).external;
  if (typeof external !== "object" || external === null) return [];
  return PROVIDERS.filter((name) => (external as Record<string, unknown>)[name] === true);
}
