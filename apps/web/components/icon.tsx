import type { ReactNode } from "react";

const PATHS = {
  dashboard: <path d="M4 4h7v9H4zM15 4h5v5h-5zM15 13h5v7h-5zM4 17h7v3H4z" />,
  scan: <path d="M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 9h8M8 12h8M8 15h5" />,
  queries: <path d="M4 5h16v11h-9l-4 4v-4H4zM8 9h8M8 12h5" />,
  competitors: <path d="M5 20V10M12 20V4M19 20v-7M3 20h18" />,
  improve: <path d="M13 20H5V4h10l4 4v3M9 9h5M9 13h3M14 18l5-5 2 2-5 5h-2z" />,
  results: <path d="M4 12.5 9.5 18 20 6.5" />,
  blog: <path d="M5 19l1-4L16 5l3 3L9 18zM13 20h7" />,
  pages: <path d="M4 4h16v16H4zM4 9h16M10 9v11" />,
  offsite: <path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6" />,
  home: <path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z" />,
  settings: <path d="M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4" />,
  admin: <path d="M12 3l8 3v6c0 4.5-3.2 7.7-8 9-4.8-1.3-8-4.5-8-9V6zM9 12l2 2 4-4" />,
  help: (
    <path d="M9 9a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.2-1.5 2.4M12 17.5v.5M3 12a9 9 0 1 0 18 0 9 9 0 0 0-18 0z" />
  ),
  info: <path d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5M12 8v.5" />,
  lock: <path d="M6 11h12v9H6zM9 11V8a3 3 0 0 1 6 0v3" />,
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  gap: <path d="M8 12h8" />,
  close: <path d="M6 6l12 12M18 6L6 18" />,
  show: (
    <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z" />
  ),
  hide: (
    <path d="M10 5.7c.6-.1 1.3-.2 2-.2 6 0 9.5 6.5 9.5 6.5a17 17 0 0 1-2.6 3.3M6.3 7.2A16 16 0 0 0 2.5 12S6 18.5 12 18.5c1.7 0 3.2-.5 4.5-1.2M10 9.8a3 3 0 0 0 4.2 4.2M4 4l16 16" />
  ),
  person: <path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM5 20c.6-3.4 3.4-5 7-5s6.4 1.6 7 5" />,
} satisfies Record<string, ReactNode>;

export type IconName = keyof typeof PATHS;

/** One set of signs with one stroke. The words beside it say what it means. */
export const Icon = ({ name, size = 20 }: { name: IconName; size?: number }) => (
  <svg
    className="icon"
    viewBox="0 0 24 24"
    width={size}
    height={size}
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    {PATHS[name]}
  </svg>
);
