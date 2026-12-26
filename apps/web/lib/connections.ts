import "server-only";

/** Google and GitHub are connected in Settings and in setup. This remembers which of the two a
 * customer came from while they are at Google or GitHub, so they come back to the same place. */
export const CONNECT_COOKIE = "kyro_connect_from";
const PLACES = {
  settings: "/settings?tab=connections",
  setup: "/setup?step=connections",
  blog: "/blog-writer?from=connections",
} as const;
export type Place = keyof typeof PLACES;

/** Anything unknown means Settings, so the address never comes from the browser. */
export const placeOf = (value: unknown): Place =>
  value === "setup" || value === "blog" ? value : "settings";
export const connectionsAt = (place: Place) => PLACES[place];

export const CONNECTION_NOTICES: Record<string, string> = {
  "google-connected": "Google is connected. Choose a property for each product.",
  "google-chosen": "Saved. The first import runs within the hour.",
  "google-expired": "That Google window expired. Connect again.",
  "google-denied": "Google access was not given, so nothing was connected.",
  "google-no-access":
    "Google gave no access to Analytics or Search Console. Connect again and tick both boxes.",
  "google-plan": "Google data starts on Starter.",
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

export const CONNECTION_FAILURES = [
  "google-failed",
  "google-expired",
  "google-denied",
  "google-no-access",
  "github-failed",
  "github-expired",
  "github-not-yours",
];
