/** Plain words for the codes that the API stores. */

const SCAN_ERRORS: Record<string, string> = {
  unreachable: "We could not open this website. Check the address, or try again later.",
  http_error: "The website answered with an error instead of its home page.",
  robots_blocked:
    "The website's robots.txt file does not let Kyro read it, so we did not. You can allow KyroBot there, or fill in the details yourself.",
  not_html: "This address does not lead to a web page.",
  queue_unavailable: "We could not start the scan. Please try again in a few minutes.",
};

export function scanError(code: string | null | undefined): string {
  return (code && SCAN_ERRORS[code]) || "The scan stopped because of a problem on our side.";
}

export function questionError(code: string | null | undefined): string {
  // FR-10.8: the same words whether a spend cap or a failing provider stopped it.
  if (code?.startsWith("spend_cap") || code === "provider_paused")
    return "Temporarily paused, try again later. This question does not count in your score.";
  return "The assistant did not give a usable answer. This does not count in your score.";
}

const UTC = { timeZone: "UTC" } as const;

/** A calendar date such as a week's Monday ("2026-12-14") or the day of a timestamp, as "14 Dec 2026". */
export function date(day: string): string {
  return new Date(`${day.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-GB", {
    ...UTC,
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export function dateTime(iso: string): string {
  const date = new Date(iso);
  const day = date.toLocaleDateString("en-GB", {
    ...UTC,
    day: "numeric",
    month: "short",
    year: "numeric",
  });
  const time = date.toLocaleTimeString("en-GB", { ...UTC, hour: "2-digit", minute: "2-digit" });
  return `${day}, ${time} UTC`;
}

// ISO 3166-1 alpha-2. The names come from the browser's and Node's own data.
const CODES =
  "AE AF AL AM AO AR AT AU AZ BA BB BD BE BF BG BH BI BJ BN BO BR BS BT BW BY BZ CA CD CF CG CH CI CL CM CN CO CR CU CV CY CZ DE DJ DK DM DO DZ EC EE EG ER ES ET FI FJ FR GA GB GD GE GH GM GN GQ GR GT GW GY HK HN HR HT HU ID IE IL IN IQ IR IS IT JM JO JP KE KG KH KI KM KN KP KR KW KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MG MH MK ML MM MN MO MR MT MU MV MW MX MY MZ NA NE NG NI NL NO NP NR NZ OM PA PE PG PH PK PL PS PT PW PY QA RO RS RU RW SA SB SC SD SE SG SI SK SL SM SN SO SR SS ST SV SY SZ TD TG TH TJ TL TM TN TO TR TT TV TW TZ UA UG US UY UZ VA VC VE VN VU WS YE ZA ZM ZW";

const names = new Intl.DisplayNames("en", { type: "region" });

export type Country = { code: string; name: string };

export const countries: Country[] = CODES.split(" ")
  .map((code) => ({ code, name: names.of(code) ?? code }))
  .sort((a, b) => a.name.localeCompare(b.name, "en"));

export function place(city: string | null, country: string | null): string {
  return [city, country && (names.of(country) ?? country)].filter(Boolean).join(", ");
}
