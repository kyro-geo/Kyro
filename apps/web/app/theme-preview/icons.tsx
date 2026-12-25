import type { ReactNode } from "react";

const PATHS: Record<string, ReactNode> = {
  Dashboard: <path d="M4 4h7v9H4zM15 4h5v5h-5zM15 13h5v7h-5zM4 17h7v3H4z" />,
  "Website Scan": <path d="M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 9h8M8 12h8M8 15h5" />,
  "AI Queries": <path d="M4 5h16v11h-9l-4 4v-4H4zM8 9h8M8 12h5" />,
  Competitors: <path d="M5 20V10M12 20V4M19 20v-7M3 20h18" />,
  "Improve Pages": <path d="M13 20H5V4h10l4 4v3M9 9h5M9 13h3M14 18l5-5 2 2-5 5h-2z" />,
  Results: <path d="M4 12.5 9.5 18 20 6.5" />,
  "Blog Writer": <path d="M5 19l1-4L16 5l3 3L9 18zM13 20h7" />,
  "Page Builder": <path d="M4 4h16v16H4zM4 9h16M10 9v11" />,
  "Off-Site": <path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6" />,
  "Landing page": <path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z" />,
  Settings: <path d="M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4" />,
  Help: (
    <path d="M9 9a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.2-1.5 2.4M12 17.5v.5M3 12a9 9 0 1 0 18 0 9 9 0 0 0-18 0z" />
  ),
  lock: <path d="M6 11h12v9H6zM9 11V8a3 3 0 0 1 6 0v3" />,
};

/** One set, one stroke, in place of the emoji and unicode signs. */
export const Icon = ({ name, size = 20 }: { name: string; size?: number }) => (
  <svg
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
