import Link from "next/link";

/**
 * Kyro mark: a citation bracket plus a chevron form the K, like the [1] marker in an AI answer.
 * Colours come from theme variables: iris on dark, orange on light.
 */
export function LogoMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={className} aria-hidden="true">
      <rect x=".75" y=".75" width="38.5" height="38.5" rx="10.25" style={{ fill: "rgb(var(--ink-900))", stroke: "rgb(var(--iris-400))" }} strokeWidth="1.5" />
      <path d="M16.5 10h-4v20h4" style={{ stroke: "rgb(var(--fg))" }} strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" fill="none" />
      <path d="M27.5 10.5 19 20l8.5 9.5" style={{ stroke: "rgb(var(--iris-400))" }} strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" fill="none" />
    </svg>
  );
}

export function Logo({ href = "/", size = "md" }: { href?: string; size?: "md" | "lg" }) {
  return (
    <Link href={href} className="group inline-flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-iris-400/60" aria-label="Kyro home">
      <span className="transition-transform duration-500 ease-[cubic-bezier(.16,1,.3,1)] [filter:drop-shadow(0_6px_14px_rgb(var(--iris-500)/.35))] group-hover:-rotate-6 group-hover:scale-105">
        <LogoMark className={size === "lg" ? "h-9 w-9" : "h-7 w-7"} />
      </span>
      <span className={`font-display font-extrabold tracking-[-0.04em] text-white ${size === "lg" ? "text-2xl" : "text-xl"}`}>
        kyro<span className="text-iris-400">.</span>
      </span>
    </Link>
  );
}
